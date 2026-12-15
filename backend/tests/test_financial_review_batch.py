"""Mock Data. Exact source replay must never imply automatic promotion."""
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.models import Company, FinancialExtractionCandidate as Candidate, FinancialMetric, RawDocument
from app.services.sec_xbrl_extractor import extract_xbrl_candidates


@pytest.fixture
def sample(db):
    issuer = Company(name="Mock Data issuer", ticker="MOCK", cik="1234", market="US", currency="USD")
    db.add(issuer)
    db.commit()
    observation = dict(start="2024-01-01", end="2024-12-31", filed="2025-02-14",
                       accn="0000001234-25-000001", val=100, fy=2024, fp="FY", form="10-K")
    facts = {"cik": 1234, "facts": {"us-gaap": {
        "Revenues": {"units": {"USD": [observation]}},
        "ShareBasedCompensation": {"units": {"USD": [{**observation, "val": 0}]}}}}}
    def fetch(*args, **kwargs):
        return SimpleNamespace(json=lambda: facts, raise_for_status=lambda: None, status_code=200)
    extract_xbrl_candidates(db, issuer.id, http_get=fetch)
    rows = list(db.scalars(select(Candidate).order_by(Candidate.id)))
    assert len(rows) == 2
    return f"/api/companies/{issuer.id}/financial-statements/review-batch", rows, fetch


def test_confirm_only_exact_source_matches_and_refresh_is_idempotent(sample, db, client):
    url, rows, fetch = sample
    plan = client.get(url).json()["data"]
    assert {i["kind"] for i in plan["items"]} == {"component", "statement"}
    assert all(i["eligible"] for i in plan["items"])
    assert all(r.review_status == "needs_review" for r in rows)
    request = {"fingerprint": plan["fingerprint"], "candidate_ids": [r.id for r in rows]}
    result = client.post(url, json=request)
    assert result.status_code == 200, result.text
    assert db.scalar(select(FinancialMetric)) is None
    for row in rows:
        db.refresh(row)
        assert row.review_status == "reviewed"
        assert row.source_locator_json["batch_review"]["fingerprint"] == request["fingerprint"]
    queue = f"/review-queue?domain=financial&company_id={rows[0].company_id}"
    assert client.get(queue + "&state=needs_review").json()["data"]["total"] == 0
    in_progress = client.get(queue + "&state=in_progress").json()["data"]
    assert in_progress["total"] == 2 and in_progress["domain_counts"]["financial"] == 2
    assert all(item["action"] == "Check promotion status" for item in in_progress["items"])
    assert client.post(url, json=request).status_code == 409
    assert extract_xbrl_candidates(db, rows[0].company_id, http_get=fetch)["created_count"] == 0


@pytest.mark.parametrize("problem", ["changed", "unit", "amended", "conflict", "wrong_capture", "duplicate"])
def test_fail_closed_even_with_current_fingerprint(sample, client, db, problem):
    url, rows, _ = sample
    plan = client.get(url).json()["data"]
    row = rows[0]
    if problem == "changed":
        row.value += 5
    elif problem == "unit":
        row.unit = None
    elif problem == "amended":
        row.source_locator_json = {**row.source_locator_json, "form": "10-K/A"}
    elif problem == "wrong_capture":
        db.get(RawDocument, row.raw_document_id).raw_payload_json = {}
    else:
        db.add(Candidate(**{c.name: getattr(row, c.name) for c in Candidate.__table__.columns
                            if c.name != "id" and c.name != "value"}, value=row.value + int(problem == "conflict")))
    db.commit()
    payload = {"candidate_ids": [r.id for r in rows], "fingerprint": plan["fingerprint"]}
    assert client.post(url, json=payload).status_code == 409
    current = client.get(url).json()["data"]
    item = next(i for i in current["items"] if i["id"] == row.id)
    assert not item["eligible"]
    if problem in {"conflict", "duplicate"}:
        assert item["kind"] == problem
    assert client.post(url, json={**payload, "fingerprint": current["fingerprint"]}).status_code == 409
    assert all(r.review_status == "needs_review" for r in db.scalars(select(Candidate)))


def test_automatic_triage_partitions_pending_only_and_never_writes(sample, db, client):
    url, rows, _ = sample
    assert client.get(url).json()["data"]["exception_count"] == 0
    rows[1].unit = "USD million"
    db.commit()
    report = client.get(url).json()["data"]
    assert (report["exception_count"], report["matched_count"]) == (1, 1)
    assert [r["id"] for r in report["items"] if not r["eligible"]] == [rows[1].id]
    assert all(r.review_status == "needs_review" for r in rows)
    rows[1].review_status = "rejected"
    db.commit()
    refreshed = client.get(url).json()["data"]
    assert (refreshed["exception_count"], refreshed["matched_count"]) == (0, 1)
    assert refreshed["fingerprint"] != report["fingerprint"]


def test_comparison_replays_two_filings_and_separates_revisions(sample, client, db):
    url, rows, fetch = sample
    assert client.get(url).json()["data"]["filings"] is None
    facts = fetch().json()
    revenues = facts["facts"]["us-gaap"]["Revenues"]["units"]["USD"]
    current = revenues[0]
    prior = dict(current, start="2023-01-01", end="2023-12-31", accn="0000001234-24-000010",
                 fy=2023, val=80, filed="2024-02-12")
    revenues.extend([prior, dict(prior, accn=current["accn"], filed=current["filed"], val=83)])
    extract_xbrl_candidates(db, rows[0].company_id, http_get=fetch)
    report = client.get(url).json()["data"]["filings"]
    assert report["previous"]["accession"] == prior["accn"]
    assert report["latest"]["accession"] == current["accn"]
    assert {(r["basis"], r["previous"], r["latest"], r["delta"]) for r in report["changes"]} == {
        ("annual", 80, 100, 20), ("revision", 80, 83, 3)}
    assert report["held"] == ["share_compensation_expense"]
    assert db.scalar(select(FinancialMetric)) is None
    for doc in db.scalars(select(RawDocument)):
        doc.content_hash = f"changed-{doc.id}"
    db.commit()
    assert client.get(url).json()["data"]["filings"] is None


@pytest.mark.parametrize("invalid", [{"dimensions": {"a": 1}}, {"start": "2023-03-01"}, {"val": 89}])
def test_incomparable_or_conflicting_filing_rows_cannot_produce_change(sample, client, db, invalid):
    url, rows, fetch = sample
    obs = fetch().json()["facts"]["us-gaap"]["Revenues"]["units"]["USD"]
    prior = dict(obs[0], start="2023-01-01", end="2023-12-31", accn="0000001234-24-000010",
                 fy=2023, val=80, filed="2024-02-12")
    obs.extend([prior, dict(prior, **invalid)])
    extract_xbrl_candidates(db, rows[0].company_id, http_get=fetch)
    report = client.get(url).json()["data"]["filings"]
    assert report is None or ("revenue" in report["held"] and not report["changes"])


def test_amendment_compares_same_period_without_auto_review(sample, client, db):
    url, rows, fetch = sample
    obs = fetch().json()["facts"]["us-gaap"]["Revenues"]["units"]["USD"]
    obs.append(dict(obs[0], form="10-K/A", filed="2025-04-02", accn="0000001234-25-000002", val=0))
    extract_xbrl_candidates(db, rows[0].company_id, http_get=fetch)
    response = client.get(url).json()["data"]
    report = response["filings"]
    assert report["latest"]["url"].endswith("1234/000000123425000002/0000001234-25-000002-index.html")
    assert report["latest"]["form"] == "10-K/A"
    assert [(item["basis"], item["delta"]) for item in report["changes"]] == [("revision", -100)]
    assert any(row["kind"] == "amendment" and not row["eligible"] for row in response["items"])


def test_decisions_group_matches_and_expand_to_original_identities(sample, db, client):
    url, rows, _ = sample
    path = f"/review-queue?state=needs_review&company_id={rows[0].company_id}"
    data = client.get(path + "&view=decisions").json()["data"]
    assert data["group_total"] == 1 and data["total"] == 2
    group = data["groups"][0]
    assert group["kind"] == "matches" and group["count"] == 2
    assert {member["record_id"] for member in group["members"]} == {r.id for r in rows}
    records = client.get(path + "&view=records").json()["data"]
    assert records["group_total"] == 2
    assert {g["members"][0]["identity"] for g in records["groups"]} == {r["identity"] for r in group["members"]}
    assert all(row.review_status == "needs_review" for row in rows)
    rows[0].source_locator_json = {}
    db.commit()
    partial = client.get(path + "&view=decisions").json()["data"]
    assert partial["total"] == 2 and partial["group_total"] == 2
    assert partial["source_status"] == "partial" and partial["gaps"]


def test_read_only_preview_binds_reviewer_cutoff_and_exact_selection(sample, client, db, monkeypatch):
    from app.services import financial_review_batch as batch
    from app.schemas.financials import ReviewBatchRequest
    from fastapi import HTTPException
    from datetime import timedelta

    url, rows, _ = sample
    request = dict(candidate_ids=[rows[0].id], fingerprint=client.get(url).json()["data"]["fingerprint"])
    assert client.post(url, json=request).status_code == 409
    preview = client.post(url + "/preview", json=request).json()["data"]
    assert preview["samples"][0]["candidate_id"] == rows[0].id
    assert preview["remaining_matches"] == 1 and preview["exception_counts"] == {}
    assert preview["expires_at"] > preview["checked_at"]
    assert all(row.review_status == "needs_review" for row in rows)
    confirm = dict(request, fingerprint=preview["fingerprint"])
    assert client.post(url, json=dict(confirm, candidate_ids=[rows[1].id])).status_code == 409
    with pytest.raises(HTTPException) as exc:
        batch.review_batch(db, rows[0].company_id, request=ReviewBatchRequest(**confirm), user_id="other")
    assert exc.value.status_code == 409
    with monkeypatch.context() as patch:
        clock = batch._now
        patch.setattr(batch, "_now", lambda: clock() + timedelta(minutes=16))
        assert client.post(url, json=confirm).status_code == 409
    assert client.post(url, json=confirm).status_code == 200
    assert client.post(url, json=confirm).status_code == 409
    db.refresh(rows[1])
    assert rows[1].review_status == "needs_review"


def test_preview_limit_and_change_before_commit(sample, client, db):
    url, rows, _ = sample
    request = dict(candidate_ids=[r.id for r in rows], fingerprint=client.get(url).json()["data"]["fingerprint"])
    for endpoint in (url + "/preview", url):
        for n, code in [(250, 409), (251, 422)]:
            assert client.post(endpoint, json=dict(request, candidate_ids=list(range(1, n + 1)))).status_code == code
    checked = client.post(url + "/preview", json=request).json()["data"]
    rows[0].value += 1
    db.commit()
    assert client.post(url, json=dict(request, fingerprint=checked["fingerprint"])).status_code == 409
    assert all(row.review_status == "needs_review" for row in db.scalars(select(Candidate)))


def test_preview_and_confirm_exactly_250_source_matches(sample, client, db):
    url, rows, _ = sample
    # Mock Data. Five annual histories per fixture. Use distinct periods and
    # metrics across captures to exercise the actual replay, not a stub.
    for start in range(1995, 2020, 5):
        facts = {}
        for n, concept in enumerate(["Revenues", "OperatingIncomeLoss", "PaymentsOfDividends",
            "DepreciationDepletionAndAmortization", "PaymentsForRepurchaseOfCommonStock",
            "PaymentsToAcquirePropertyPlantAndEquipment", "ProceedsFromStockIssuance",
            "RepaymentsOfLongTermDebt", "ProceedsFromIssuanceOfLongTermDebt", "ShareBasedCompensation"]):
            values = [dict(start=f"{year}-01-01", end=f"{year}-12-31", filed=f"{year+1}-02-14",
                      accn=f"0000001234-{(year+1)%100:02d}-000001", val=year + n, fy=year, fp="FY", form="10-K")
                      for year in range(start, start+5)]
            facts[concept] = {"units":{"USD": values}}
        extract_xbrl_candidates(db, rows[0].company_id, http_get=lambda *args, **kwargs: SimpleNamespace(
            json=lambda: {"cik":1234,"facts":{"us-gaap":facts}}, raise_for_status=lambda: None, status_code=200))
    report = client.get(url).json()["data"]
    ids = [item["id"] for item in report["items"] if item["eligible"]]
    assert len(ids) == 252
    batch, = client.get("/review-queue?state=needs_review&view=decisions").json()["data"]["match_batches"]
    assert batch["count"] == 252 and len(batch["candidate_ids"]) == 250
    selected = dict(candidate_ids=batch["candidate_ids"], fingerprint=batch["preview_token"])
    assert client.post(url + "/preview", json=selected).json()["data"]["remaining_matches"] == 2
    payload = dict(candidate_ids=ids[:250], fingerprint=report["fingerprint"])
    preview = client.post(url + "/preview", json=payload).json()["data"]
    assert preview["remaining_matches"] == 2 and len(preview["candidate_ids"]) == 250
    saved = client.post(url, json=dict(payload, fingerprint=preview["fingerprint"]))
    assert saved.status_code == 200 and len(saved.json()["data"]) == 250
    assert client.get(url).json()["data"]["matched_count"] == 2
    assert db.scalar(select(FinancialMetric)) is None


def test_private_receipts_reopen_history_and_recheck_stale_evidence(sample, client, db):
    from app.models import FinancialReceipt
    from app.services.financial_receipts import evidence_report
    url, rows, _ = sample
    path = url.replace("review-batch", "evidence-review")
    def current():
        result = client.get(path)
        assert result.status_code == 200, result.text
        return result.json()["data"]["items"][0]
    first = current()
    command = dict(candidate_id=first["id"], fingerprint=first["fingerprint"], decision="retain", reason="Checked annual report")
    assert client.post(path, json=dict(command, reason=" ")).status_code == 422
    assert client.post(path, json=command).status_code == 200
    assert client.post(path, json=command).status_code == 409
    retained = current()
    assert retained["status"] == "checked" and retained["review_status"] == "needs_review"
    assert len(retained["history"]) == 1
    assert all(not item["history"] and item["status"] != "checked" for item in
               evidence_report(db, rows[0].company_id, "other")["items"])
    reopened = {**command, "decision":"reopen", "fingerprint":retained["fingerprint"]}
    assert client.post(path, json=reopened).status_code == 200
    history = current()["history"]
    assert history[1]["supersedes_id"] == history[0]["id"]
    assert current()["status"] == "unresolved"
    assert client.post(path, json=dict(command, fingerprint=current()["fingerprint"])).status_code == 200
    before = current()
    db.get(RawDocument, rows[0].raw_document_id).raw_payload_json = {}
    db.commit()
    assert current()["status"] == "changed"
    assert client.post(path, json=dict(reopened, fingerprint=before["fingerprint"])).status_code == 409
    assert db.query(FinancialReceipt).count() == 3
    assert db.scalar(select(FinancialMetric)) is None


def test_amendment_chain_and_proposals_do_not_approve_replacements(sample, db, client):
    url, rows, _ = sample
    path = url.replace("review-batch", "evidence-review")
    old = rows[0]
    for number in (2, 3):
        loc = dict(old.source_locator_json, form="10-K/A", accession=f"amendment-{number}", fact_value=old.value+number)
        db.add(Candidate(**{c.name:getattr(old, c.name) for c in Candidate.__table__.columns
            if c.name not in {"id","value","source_locator_json"}}, value=old.value+number, source_locator_json=loc))
    db.commit()
    report = client.get(path).json()["data"]
    first = next(item for item in report["items"] if item["id"] == old.id)
    assert first["kind"] == "amendment" and len(first["comparisons"]) == 2
    assert all(item["status"] == "amendment" for item in first["comparisons"])
    proposal = dict(candidate_id=old.id, decision="propose", reason="Investigate the difference",
                    fingerprint=first["fingerprint"], replacement_id=rows[1].id)
    assert client.post(path, json=proposal).status_code == 422
    proposal["replacement_id"] = first["comparisons"][0]["candidate_id"]
    assert client.post(path, json=proposal).status_code == 200
    assert all(c.review_status == "needs_review" for c in db.scalars(select(Candidate)))


def test_two_captures_repeat_exactly_then_an_amendment_breaks_the_decision(sample, db, client):
    url, rows, fetch = sample
    path = url.replace("review-batch", "evidence-review")
    report = client.get(url).json()["data"]
    command = {"fingerprint":report["fingerprint"], "candidate_ids":[r.id for r in rows]}
    assert client.post(url, json=command).status_code == 200
    assert extract_xbrl_candidates(db, rows[0].company_id, http_get=fetch)["created_count"] == 0
    assert client.get(path).json()["data"]["counts"] == {"checked":2}
    values = fetch().json()["facts"]["us-gaap"]["Revenues"]["units"]["USD"]
    values.append(dict(values[0], filed="2025-03-01", form="10-K/A", accn="0000001234-25-000002"))
    assert extract_xbrl_candidates(db, rows[0].company_id, http_get=fetch)["created_count"] == 1
    assert extract_xbrl_candidates(db, rows[0].company_id, http_get=fetch)["created_count"] == 0
    items = client.get(path).json()["data"]["items"]
    assert len(items) == 3
    assert [row["status"] for row in items if row["metric"] == "revenue"] == ["changed", "changed"]
    assert all(len(row["history"]) <= 1 for row in items)
    assert next(row for row in items if row["form"] == "10-K/A")["history"] == []
    assert client.get(url).json()["data"]["exception_count"] == 1


def test_receipt_cutoff_and_correction_do_not_rewrite_a_previous_decision(sample, client, db):
    url, rows, _ = sample
    path = url.replace("review-batch","evidence-review")
    item = client.get(path).json()["data"]["items"][0]
    retained = client.post(path, json=dict(candidate_id=item["id"], fingerprint=item["fingerprint"],
        decision="retain", reason="From original")).json()["data"]
    corrected = client.patch(f'/api/financial-line-items/{item["id"]}/override', json={"value":123, "unit":"USD"})
    assert corrected.status_code == 200
    current = client.get(path).json()["data"]["items"][0]
    assert current["status"] != "checked" and current["history"][-1]["decision"] == "overridden"
    url = f'{path}/{item["id"]}/history'
    earlier = client.get(url, params={"recorded_through":retained["created_at"]}).json()["data"]
    assert earlier == [retained]
    assert client.get(url, params={"recorded_through":"2026-01-01T00:00:00"}).status_code == 422
    assert len(client.get(url).json()["data"]) == 2


def test_today_prepares_matches_across_pages_without_confirming(sample, client, db):
    from app.models import FinancialReceipt

    url, rows, _ = sample
    path = f"/review-queue?state=needs_review&company_id={rows[0].company_id}&limit=1"
    assert client.get(path + "&view=records").json()["data"]["match_batches"] == []
    initial = client.get(path + "&view=decisions").json()["data"]
    batch, = initial["match_batches"]
    assert batch["count"] == 2 and batch["components"] == 1 and batch["ticker"] == "MOCK"
    request = dict(candidate_ids=batch["candidate_ids"], fingerprint=batch["preview_token"])
    assert client.post(url, json=request).status_code == 409
    assert client.post(url + "/preview", json=dict(request, candidate_ids=[rows[0].id])).status_code == 409
    result = client.post(url + "/preview", json=request)
    assert result.status_code == 200
    proof = result.json()["data"]
    assert len(proof["samples"]) == 2 and not proof["exception_counts"]
    assert db.scalar(select(FinancialReceipt)) is None
    assert all(row.review_status == "needs_review" for row in rows)
    rows[0].unit = None
    db.commit()
    assert client.post(url + "/preview", json=request).status_code == 409
    assert client.post(url, json=dict(request, fingerprint=proof["fingerprint"])).status_code == 409
    after = client.get(path + "&view=decisions").json()["data"]
    remaining, = after["match_batches"]
    assert remaining["candidate_ids"] == [rows[1].id] and remaining["page"] == 2
    preview = client.post(url + "/preview", json=dict(candidate_ids=remaining["candidate_ids"],
        fingerprint=remaining["preview_token"])).json()["data"]
    assert sum(preview["exception_counts"].values()) == 1
    approved = dict(candidate_ids=preview["candidate_ids"], fingerprint=preview["fingerprint"])
    assert client.post(url, json=approved).status_code == 200
    assert client.post(url, json=approved).status_code == 409
    assert client.get(path + "&view=decisions").json()["data"]["match_batches"] == []
    assert db.scalar(select(FinancialMetric)) is None
    assert db.get(Candidate, rows[0].id).review_status == "needs_review"


def test_private_next_review_reuses_only_unchanged_evidence(sample, db, client):
    from app.models import FinancialReceipt
    from app.services.financial_receipts import evidence_report
    url, rows, _ = sample
    row = rows[0]
    path = url.replace("review-batch", "evidence-review")
    def item():
        return next(i for i in client.get(path).json()["data"]["items"] if i["id"] == row.id)
    assert item()["next_review"] == "batch"
    row.extraction_warnings = "Mock Data scope"
    db.commit()
    assert item()["next_review"] == "inspect"
    command = dict(candidate_id=row.id, decision="retain", reason="Mock Data original", fingerprint=item()["fingerprint"])
    assert client.post(path, json=command).status_code == 200
    kept = item()
    assert kept["next_review"] == "checked" and not kept["changes"]
    assert item()["fingerprint"] == kept["fingerprint"]
    assert evidence_report(db, row.company_id, "another")["items"][0]["next_review"] == "inspect"
    # A locator or context correction must invalidate even when the headline amount did not move.
    row.extraction_warnings = "Mock Data changed warning"
    db.commit()
    assert item()["next_review"] == "recheck" and "source details" in item()["changes"]
    assert client.post(path,json=dict(command,fingerprint=kept["fingerprint"])).status_code == 409
    assert client.post(path,json=dict(command,fingerprint=item()["fingerprint"])).status_code == 200
    db.add(Candidate(**{c.name: getattr(row,c.name) for c in Candidate.__table__.columns
                         if c.name not in {"id","source_locator_json"}},
                     source_locator_json=dict(row.source_locator_json,form="10-K/A",accession="amendment")))
    db.commit()
    revised = item()
    assert revised["next_review"] == "recheck" and "related filings" in revised["changes"]
    assert revised["value"] == kept["value"]
    assert client.post(path,json=dict(command,decision="unresolved",fingerprint=revised["fingerprint"])).status_code == 200
    assert item()["next_review"] == "open"
    assert client.post(path,json=dict(command,decision="reopen",fingerprint=item()["fingerprint"])).status_code == 200
    assert item()["next_review"] == "inspect"
    db.get(RawDocument,row.raw_document_id).raw_payload_json = {}
    db.commit()
    assert "source capture" in item()["changes"]
    assert db.query(FinancialReceipt).count() == 4 and db.scalar(select(FinancialMetric)) is None
    assert row.review_status == "needs_review"


def test_check_reopens_when_a_different_statement_contributor_changes(sample, client, db):
    url, rows, _ = sample
    path = url.replace("review-batch","evidence-review")
    def create(metric, value):
        row = Candidate(company_id=rows[0].company_id, raw_document_id=rows[0].raw_document_id,
            fiscal_year=2024, period_type="annual", metric_code=metric, reported_label="Mock Data",
            unit="USD", value=value, source_text="Mock Data",
            source_locator_json=dict(rows[0].source_locator_json, concept=metric, fact_value=value))
        db.add(row)
        return row
    net = create("net_income", 80)
    tax = create("tax_expense", 20)
    db.commit()
    def read_net():
        return next(item for item in client.get(path).json()["data"]["items"] if item["id"] == net.id)
    original = read_net()
    command = dict(candidate_id=net.id, decision="retain", reason="Inspect tax separately",
                   fingerprint=original["fingerprint"])
    assert client.post(path, json=command).status_code == 200
    assert read_net()["next_review"] == "checked"
    create("unrelated_metric", 131)
    db.commit()
    assert read_net()["next_review"] == "checked"
    tax.value = 21
    db.commit()
    changed = read_net()
    assert changed["next_review"] == "recheck" and "statement checks" in changed["changes"]
    assert changed["value"] == original["value"]


def test_text_only_correction_expires_the_batch(sample,db,client):
    url, rows, _ = sample
    token = client.get(url).json()["data"]["fingerprint"]
    db.get(RawDocument,rows[0].raw_document_id).raw_text="Mock Data correction without an amount change"
    db.commit()
    body={"fingerprint":token,"candidate_ids":[r.id for r in rows]}
    assert client.post(url+"/preview",json=body).status_code==409
    assert client.post(url,json=body).status_code==409
    assert not db.scalar(select(FinancialMetric))
