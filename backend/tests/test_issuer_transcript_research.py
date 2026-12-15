"""Mock Data for extraction and authorization. Genuine filing proofs use four separately retained SEC originals."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256

import pytest
from sqlalchemy import func, select

from app.api.dependencies import get_current_user
from app.main import app
from app.models import Company, ProcessingRun, RawDocument
from app.models.transcript_research import TranscriptPassageReview
from app.providers.research_sources import issuer_transcripts as source
from app.services import transcript_research as tr
from app.services.processing_run_visibility import visible_processing_run_filter


@pytest.fixture
def pilot(db, monkeypatch):
    company = Company(name="Mock Data", ticker="MOCK", cik=source.CIK, market="US")
    db.add(company)
    db.commit()
    originals = {}
    editions = []
    for e in source.EDITIONS:
        count = "200" if e.version == 1 else "two"
        text = (
            "<html><body><div>Barry Elson - Bally Total Fitness Holding Corporation - Acting CEO</div>"
            "<div>We expect our membership revenues to increase next year.</div>"
            f"<div>We accomplished cost savings from closing {count} underperforming clubs.</div>"
            "<div>Our goal is to improve our financial position.</div>"
            "<div>We are not giving guidance on free cash flow.</div></body></html>"
        )
        originals[e.url] = text
        editions.append(replace(e, digest=sha256(text.encode()).hexdigest()))
    monkeypatch.setattr(tr, "EDITIONS", tuple(editions))
    monkeypatch.setattr(tr, "BY_ACCESSION", {e.accession: e for e in editions})
    monkeypatch.setattr(source, "fetch_sec_filing_text", lambda url, **kwargs: originals[url])
    monkeypatch.setattr(
        tr,
        "discover_filings",
        lambda start, cutoff, agent: (
            {
                e.accession: {
                    "published_at": e.published.isoformat(),
                    "form": "8-K" if e.version == 1 else "8-K/A",
                }
                for e in editions
                if start <= e.published.date() and e.published <= cutoff
            },
            1,
        ),
    )
    return company, originals


def test_repeated_poll_keeps_original_cutoff_anchors_and_private_review(client, db, pilot):
    co, originals = pilot
    path = f"/api/companies/{co.id}/source-adapters/transcript-research"
    req = {"as_of": "2007-03-16", "overlap_days": 365}
    assert client.get(path).json()["data"]["calls"] == []
    assert client.post(path, json={**req, "replay": True}).status_code == 409
    before = client.post(path, json={**req, "published_before": "2007-03-16T18:00:00Z"}).json()["data"]
    assert before["created_count"] == 3
    fresh = client.post(path, json=req).json()["data"]
    assert (fresh["created_count"], fresh["duplicate_count"]) == (1, 3)
    repeats = client.post(path, json={**req, "replay": True}).json()["data"]
    assert repeats["duplicate_count"] == 4 and repeats["details"]["network_requests"] == 0
    historical = client.get(path, params={"published_before": "2007-03-16T18:00:00Z"}).json()["data"]
    assert len(historical["calls"][-1]["editions"]) == 1
    current = client.get(path).json()["data"]
    assert current["comparison"]
    first, last = current["calls"][-1]["editions"]
    orig = next(s for s in first["segments"] if s["topic"] == "Club closures")
    corr = next(s for s in last["segments"] if s["topic"] == "Club closures")
    assert (
        orig["anchor"] == corr["anchor"]
        and corr["change"] == "corrected"
        and corr["classification"] == "historical"
    )
    assert {"historical", "management_guidance", "aspiration", "explicit_non_guidance"} == {
        s["classification"] for s in last["segments"]
    }
    assert (
        last["previous_document_id"] == first["document_id"] and last["observed_at"] != last["published_at"]
    )
    review = {
        "document_id": last["document_id"],
        "anchor": corr["anchor"],
        "classification": "historical",
        "note": "Private review note",
    }
    reviewed = client.post(path + "/reviews", json=review).json()["data"]
    assert reviewed["version"] == 1 and not reviewed["numeric_assumption_allowed"]
    assert client.post(path + "/reviews", json=review).json()["data"]["id"] == reviewed["id"]
    assert (
        client.post(path + "/reviews", json={**review, "classification": "analyst_question"}).status_code
        == 422
    )
    assert client.post(path + "/reviews", json={**review, "classification": "aspiration"}).status_code == 409
    assert client.post(path + "/reviews", json={**review, "numeric_assumption": 123}).status_code == 422
    assert client.get(path).json()["data"]["reviews"][0]["note"] == "Private review note"
    assert not client.get(path, params={"published_before": "2007-03-16T18:00:00Z"}).json()["data"]["reviews"]
    for r in db.scalars(select(ProcessingRun)):
        assert "Private review note" not in str(r.metadata_json)
    app.dependency_overrides[get_current_user] = lambda: {"id": "other-owner"}
    assert client.get(path).json()["data"]["reviews"] == []
    assert (
        db.scalar(select(func.count(ProcessingRun.id)).where(visible_processing_run_filter("other-owner")))
        == 0
    )
    assert db.scalar(select(func.count(TranscriptPassageReview.id))) == 1


def test_failed_original_input_rolls_back_and_tampered_replay_is_rejected(client, db, pilot):
    co, originals = pilot
    url = f"/api/companies/{co.id}/source-adapters/transcript-research"
    req = {"as_of": "2007-03-16", "overlap_days": 365}
    last = tr.EDITIONS[-1]
    original = originals[last.url]
    originals[last.url] += "changed"
    failed = client.post(url, json=req)
    assert failed.status_code == 409 and failed.json()["errors"][0]["processing_run_id"]
    assert db.scalar(select(func.count(RawDocument.id))) == 0
    originals[last.url] = original
    assert client.post(url, json=req).status_code == 200
    row = db.scalar(select(RawDocument).order_by(RawDocument.id.desc()))
    row.raw_text += "tampered"
    db.commit()
    assert client.post(url, json={**req, "replay": True}).status_code == 409
    assert client.get(url).status_code == 409


def test_unknown_company_disabled_schedule_and_overlap_retry(client, db, pilot, monkeypatch):
    co, _ = pilot
    other = Company(name="Other issuer", ticker="OTHER", cik="0000009999", market="US")
    db.add(other)
    db.commit()
    url = f"/api/companies/{co.id}/source-adapters/transcript-research"
    unknown = url.replace(f"/{co.id}/", f"/{other.id}/")
    assert not client.get(unknown).json()["data"]["available"]
    assert client.post(unknown, json={"as_of": "2007-03-16"}).status_code == 422
    assert not tr.poll_next_schedule(db)
    assert client.put(url + "/schedule", json={"enabled": True}).status_code == 200
    now = datetime.now(UTC)
    assert tr.poll_next_schedule(db, now=now)
    assert not tr.poll_next_schedule(db, now=now + timedelta(minutes=1))
    assert client.get(url).json()["data"]["schedule"]["last_run_id"]
    assert not client.put(url + "/schedule", json={"enabled": False}).json()["data"]["enabled"]
    assert not tr.poll_next_schedule(db, now=now + timedelta(days=3))


def test_discovery_rejects_mismatched_issuer_and_unsafe_archive(monkeypatch):
    data = {
        "cik": 770944,
        "filings": {
            "recent": {"accessionNumber": [], "form": [], "filingDate": [], "acceptanceDateTime": []},
            "files": [],
        },
    }
    monkeypatch.setattr(source, "fetch_public_json", lambda *a, **k: data)
    assert source.discover_filings(
        date(2007, 3, 10), datetime(2007, 3, 16, tzinfo=UTC), "Fixture test@example.com"
    ) == ({}, 1)
    data["filings"]["files"] = [{"filingFrom": "2000-01-01", "filingTo": "2007-05-01", "name": "../unsafe"}]
    with pytest.raises(source.SourceAdapterError):
        source.discover_filings(
            date(2007, 3, 10), datetime(2007, 3, 16, tzinfo=UTC), "Fixture test@example.com"
        )
    data["cik"] = 5
    with pytest.raises(source.SourceAdapterError):
        source.discover_filings(
            date(2007, 3, 10), datetime(2007, 3, 16, tzinfo=UTC), "Fixture test@example.com"
        )


def test_submission_pin_accepts_only_a_verified_delivery_change(client, db, pilot, monkeypatch):
    co, originals = pilot
    first = tr.EDITIONS[0]
    url = f"/api/companies/{co.id}/source-adapters/transcript-research"
    request = {"as_of": "2007-03-16", "overlap_days": 365}
    # Mock Data. Model a changing SEC delivery path outside the archived issuer text.
    block = originals[first.url].replace("</body>", "</BODY>")
    monkeypatch.setattr(source, "SUBMISSION_DIGESTS", {first.accession: sha256(block.encode()).hexdigest()})
    script = '<script type="text/javascript"  src="/aaaaaa/bbbbb/ccccc/dddd/eeeeeeeeeeeeee/ffffffff/gggggg/hhhhhh"></script>'
    served = block.replace("</BODY>", script + "</BODY>")
    originals[first.url] = served
    created = client.post(url, json=request)
    assert created.status_code == 200 and created.json()["data"]["created_count"] == 4
    original_id = created.json()["data"]["raw_document_ids"][0]
    saved = db.get(RawDocument, original_id)
    assert saved.raw_text == served
    recorded = sha256(served.encode()).hexdigest()
    assert recorded != first.digest and saved.raw_payload_json["source_sha256"] == recorded
    fresh = served.replace("aaaaaa", "zzzzzz")
    originals[first.url] = fresh
    repeat = client.post(url, json=request).json()["data"]
    assert repeat["created_count"] == 0 and repeat["duplicate_count"] == 4
    assert repeat["raw_document_ids"][0] == original_id
    assert repeat["details"]["retrieved_sha256"][first.accession] == sha256(fresh.encode()).hexdigest()
    assert client.get(url).json()["data"]["calls"][0]["editions"][0]["source_sha256"] == recorded
    assert db.get(RawDocument, original_id).raw_text == served
    for changed in (served.replace("200", "201"), served.replace(script, script * 2),
                    served.replace('src="/', 'src="https://example.invalid/'), served.replace("></script>", ">text</script>")):
        originals[first.url] = changed
        assert client.post(url, json=request).status_code == 409
    # An authorized second delivery is still a modification of the first stored copy.
    saved.raw_text = fresh
    db.commit()
    assert client.get(url).status_code == 409
    assert client.post(url, json={**request, "replay": True}).status_code == 409
