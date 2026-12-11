"""FRED edge cases and normal-route replay of the hash-recorded Chicago Fed vintage."""
from datetime import date
from decimal import Decimal
import hashlib
import gzip
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import MacroObservation, MacroSeries, ProcessingRun, RawDocument
from app.providers.fred_provider import FredProvider
from app.services.market_regime_macro_provider import preview_nfci_macro_input


def basis(day):
    return {"seriess": [{"id": "MOCK", "units": "Index", "frequency": "Weekly", "seasonal_adjustment": "Not Seasonally Adjusted",
                         "realtime_start": day, "realtime_end": day}]}


def mock_request(**extra):
    return {"series_id": "MOCK", "mode": "as_of", "as_of": "2024-05-11",
            "observation_start": "2024-04-01", "observation_end": "2024-05-10", **extra}


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "mock-credential-for-intercepted-transport")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.parametrize(("values", "availability", "status"), [
    ([], "empty", "unavailable"), ([".", "."], "missing", "unavailable"),
    ([".", "0"], "partial_missing", "partial"), (["0", "-1.5"], "available", "success"),
])
def test_empty_missing_zero_and_partial_have_different_audited_meanings(client, db, configured, monkeypatch, values, availability, status):
    rows = [{"date": f"2024-04-0{i+1}", "value": v, "realtime_start": "2024-04-15", "realtime_end": "2024-05-11"} for i, v in enumerate(values)]
    monkeypatch.setattr(FredProvider, "_request", lambda self, endpoint, p:
                        basis(p["realtime_start"]) if endpoint == "series" else {"count":len(rows),"observations":rows})
    response = client.post("/api/source-adapters/fred-vintage", json=mock_request())
    assert response.status_code == 200
    result = response.json()["data"]
    assert result["status"] == status and result["details"]["observation_status"] == availability
    assert result["details"]["missing_value_count"] == values.count(".")
    assert result["details"]["numeric_count"] == len(values) - values.count(".")
    assert result["details"]["pages_complete"] and result["details"]["complete"]
    run = db.get(ProcessingRun, result["processing_run_id"])
    assert run.status == {"success": "success", "partial": "partial_success", "unavailable": "failed"}[status]
    assert db.get(RawDocument, result["raw_document_ids"][0]).raw_payload_json["raw_response"]["observations"][0]["observations"] == rows
    assert list(db.scalars(select(MacroObservation))) == []


@pytest.mark.parametrize("wrong", [{"realtime_end": "2026-01-01"}, {"units": "pch"}, {"output_type": 2}])
def test_vintage_rejects_provider_echo_for_different_request(wrong, monkeypatch):
    provider = FredProvider("mock")
    monkeypatch.setattr(provider, "_request", lambda endpoint, p: {"count": 0, "observations": [], **wrong})
    with pytest.raises(RuntimeError, match="different vintage"):
        provider.fetch_vintage_observations("MOCK", as_of=date(2024,5,1), observation_start=date(2024,1,1), observation_end=date(2024,1,1))


@pytest.mark.parametrize("mode", ["as_of", "initial_release"])
def test_overlapping_distinct_starts_are_unavailable_even_if_superseded_at_cutoff(mode, monkeypatch):
    provider = FredProvider("mock")
    rows = [{"date": "2024-01-01", "realtime_start": start, "realtime_end": "2024-03-01", "value": str(i)}
            for i,start in enumerate(["2024-02-01", "2024-02-15"])]
    monkeypatch.setattr(provider, "_request", lambda endpoint,p: {"count": 2, "observations": rows})
    with pytest.raises(RuntimeError, match="conflicting vintage"):
        provider.fetch_vintage_observations("MOCK", as_of=date(2024,5,1), observation_start=date(2024,1,1), observation_end=date(2024,1,1), mode=mode)


def test_initial_release_uses_official_request_and_only_dated_metadata(client, db, configured, monkeypatch):
    # Mock Data. A recently revised estimate has different units from the advance estimate.
    dates = {"first": "2024-04-15", "new": "2024-05-05"}
    initial_row = {"date":"2024-04-01", "value":"42", "realtime_start":dates["first"], "realtime_end":"2024-05-04"}
    newer_row = {"date":"2024-04-01", "value":"51", "realtime_start":dates["new"], "realtime_end":"2024-05-11"}
    def transport(self, endpoint, params):
        if endpoint == "series":
            assert params["realtime_start"] == params["realtime_end"]
            result = basis(params["realtime_start"])
            result["seriess"][0]["units"] = "Billions of Dollars" if params["realtime_start"] == dates["first"] else "Millions of Dollars"
            return result
        rows = [initial_row] if params["output_type"] == 4 else [initial_row,newer_row]
        return {"count":len(rows),"output_type":params["output_type"],"observations":rows}
    monkeypatch.setattr(FredProvider, "_request", transport)
    initial = client.post("/api/source-adapters/fred-vintage", json=mock_request(mode="initial_release")).json()["data"]
    latest = client.post("/api/source-adapters/fred-vintage", json=mock_request()).json()["data"]
    assert initial["raw_document_ids"] != latest["raw_document_ids"]
    for result, kind, vintage, number, units in [(initial,4,dates["first"],42,"Billions of Dollars"), (latest,1,dates["new"],51,"Millions of Dollars")]:
        item, = result["details"]["observations"]
        assert result["details"]["output_type"] == kind and item["value"] == number
        assert item["date"] == "2024-04-01" and item["realtime_start"] == vintage
        assert item["series_basis"]["units"] == units and result["details"]["retrieved_at"] > vintage
        assert db.get(ProcessingRun, result["processing_run_id"]).status == "success"


def test_retained_official_nfci_through_route_and_regime(client, db, configured, monkeypatch):
    root = Path(__file__).resolve().parents[3]
    receipt = root / "data/reviews/nfci-vintage-reconciliation-20261207.json"
    if not receipt.is_file():
        pytest.skip("Official NFCI receipt not mounted")
    ref = json.loads(receipt.read_text())
    original = root / ref["retained_original"]["path"]
    if not original.is_file():
        pytest.skip("Retained public NFCI response not mounted")
    payload = original.read_bytes()
    assert hashlib.sha256(payload).hexdigest() == ref["retained_original"]["gzip_sha256"]
    decoded = gzip.decompress(payload)
    assert hashlib.sha256(decoded).hexdigest() == ref["retained_original"]["canonical_json_sha256"]
    official = json.loads(decoded)
    def transport(self, endpoint, params):
        if endpoint == "series":
            return official["series_metadata"][params["realtime_start"]]["response"]
        return official["raw_pages"][params["offset"] // 1000]
    monkeypatch.setattr(FredProvider, "_request", transport)
    request = ref["official"]["request"]
    partial = client.post("/api/source-adapters/fred-vintage", json={**request,"max_pages":1}).json()["data"]
    full = client.post("/api/source-adapters/fred-vintage", json=request).json()["data"]
    duplicate = client.post("/api/source-adapters/fred-vintage", json=request).json()["data"]
    assert partial["status"] == "partial" and partial["fetched_count"] == 1000 and partial["details"]["expected_count"] == 3977
    assert db.get(ProcessingRun, partial["processing_run_id"]).status == "partial_success"
    assert full["status"] == "success" and full["fetched_count"] == 3977 and full["details"]["numeric_count"] == 100
    assert duplicate["raw_document_ids"] == full["raw_document_ids"] and duplicate["duplicate_count"] == 1
    assert db.get(RawDocument, full["raw_document_ids"][0]).raw_payload_json["supersedes_raw_document_id"] == partial["raw_document_ids"][0]
    assert full["details"]["latest_observation_date"] == "2026-11-27" and full["details"]["latest_vintage_start"] == "2026-12-02"
    latest = full["details"]["observations"][-1]
    assert latest["date"] == "2026-11-27" and latest["raw_value"] == "-0.407"
    assert latest["basis_vintage"] == "2026-12-02" and latest["series_basis"] == ref["official"]["basis"]
    assert list(db.scalars(select(MacroObservation))) == []
    def offline(*_args, **_kwargs):
        pytest.fail("A retained vintage replay attempted a network request")
    monkeypatch.setattr(FredProvider, "_request", offline)
    replay_request = {**request, "replay_document_id": full["raw_document_ids"][0]}
    replay = client.post("/api/source-adapters/fred-vintage", json=replay_request).json()["data"]
    assert replay["details"]["observations"] == full["details"]["observations"] and replay["created_count"] == 0
    assert replay["details"]["replayed_at"] and replay["details"]["retrieved_at"] == full["details"]["retrieved_at"]
    receipt = db.get(ProcessingRun, replay["processing_run_id"]).metadata_json["vintage_summary"]
    assert receipt["numeric_count"] == 100 and receipt["payload_sha256"] == replay["details"]["payload_sha256"]
    truncated = client.post("/api/source-adapters/fred-vintage", json={**replay_request, "max_pages": 1}).json()["data"]
    assert truncated["status"] == "partial" and truncated["raw_document_ids"] == full["raw_document_ids"]
    for updates in ({"mode":"initial_release"}, {"as_of":"2026-12-01"}, {"replay_document_id":partial["raw_document_ids"][0]}):
        refused = client.post("/api/source-adapters/fred-vintage", json={**replay_request, **updates})
        assert refused.status_code == 409
    from app.services.source_adapters.workflows import ingest_fred_vintage
    from app.schemas.source_adapters import FredVintageRequest
    from app.providers.research_sources.errors import SourceAdapterError
    with pytest.raises(SourceAdapterError) as denied:
        ingest_fred_vintage(db, FredVintageRequest(**replay_request), api_key=None, user_id="different-owner")
    assert denied.value.status_code == 404
    damaged = db.get(RawDocument, full["raw_document_ids"][0])
    damaged.raw_payload_json = {**damaged.raw_payload_json, "payload_sha256": "0" * 64}
    db.commit()
    refused = client.post("/api/source-adapters/fred-vintage", json=replay_request)
    assert refused.status_code == 409 and refused.json()["errors"][0]["code"] == "VINTAGE_REPLAY_INTEGRITY"
    series = MacroSeries(name="NFCI", provider_name="FRED", source_url="https://fred.stlouisfed.org/series/NFCI", units="Index", frequency="W")
    db.add(series)
    db.flush()
    db.add(MacroObservation(series_id=series.id, date_recorded=date.fromisoformat(latest["date"]), value=latest["value"]))
    db.commit()
    preview = client.get("/market-regime/providers/fred/macro/preview").json()["data"]
    assert Decimal(str(preview["normalized_value"])) == -(Decimal(latest["raw_value"]) * Decimal("50")) == Decimal("20.350")
    held = preview_nfci_macro_input(db, target_date=date(2026,11,27))
    assert not held["can_apply"] and held["normalized_value"] is None
    series.units = "Percent"
    db.commit()
    invalid = client.get("/market-regime/providers/fred/macro/preview").json()["data"]
    assert not invalid["can_apply"] and invalid["normalized_value"] is None


@pytest.mark.parametrize(("filename", "sha256", "expected", "status"), [
    ("gdp-initial-20200630.json", "6af19eb79d8fa23cad8f6c08139f0750b7dc4d2c70471f4cf3bbc6b57049f59b", "21537.94", "available"),
    ("gdp-revised-20200630.json", "d4b262e5abd06346c7ca7d12ce94b165f125f72c7845b98b9e903b05dc313bc0", "21539.689", "available"),
    ("gdp-prerelease-20200401.json", "39a998697efc21d3898c54b3eaf44008dbabeade9109ff3ccf473363d0da5185", None, "empty"),
    ("dgs10-20201225.json", "f7fb27df42cca574cb65e32bcca000d2701d0d13c30bd7423bd7af8d7bb8bc7c", ".", "missing"),
])
def test_original_advance_revision_and_absence(client, db, configured, monkeypatch, filename, sha256, expected, status):
    from app.providers.fred_provider import FredRequestRejected

    path = Path(__file__).resolve().parents[3] / "output/milestones/macro-vintage-20261207" / filename
    if not path.is_file():
        pytest.skip("Retained official FRED original not mounted")
    capture = json.loads(path.read_text())
    raw = capture["raw"]
    assert hashlib.sha256(json.dumps(raw, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == sha256
    calls = []
    def transport(self, endpoint, params):
        calls.append(endpoint)
        if endpoint == "series":
            return raw["series"][params["realtime_start"]]["response"]
        page, = raw["observations"]
        if params["realtime_start"] != page["realtime_start"]:
            assert filename.startswith("dgs10") and len(calls) == 1
            raise FredRequestRejected("FRED rejected the full vintage window.")
        assert params["output_type"] == page["output_type"]
        return page
    monkeypatch.setattr(FredProvider, "_request", transport)
    response = client.post("/api/source-adapters/fred-vintage", json=capture["request"])
    assert response.status_code == 200, response.text
    live = response.json()["data"]
    assert live["details"]["observation_status"] == status
    observed = live["details"]["observations"]
    assert [o["raw_value"] for o in observed] == ([] if expected is None else [expected])
    if filename.startswith("gdp-initial"):
        assert observed[0]["realtime_start"] == "2020-04-29" and observed[0]["series_basis"]["units"] == "Billions of Dollars"
    if filename.startswith("dgs10"):
        assert live["status"] == "unavailable" and observed[0]["value"] is None
        assert live["details"]["history_scope"] == "as_of_day_only" and live["details"]["latest_vintage_start"] is None
        assert calls == ["series/observations","series/observations","series"]
    monkeypatch.setattr(FredProvider, "_request", lambda *args,**kwargs: pytest.fail("Replay attempted a network request"))
    replay = client.post("/api/source-adapters/fred-vintage", json={**capture["request"], "replay_document_id":live["raw_document_ids"][0]})
    assert replay.status_code == 200
    repeated = replay.json()["data"]
    assert repeated["details"]["observations"] == observed and repeated["details"]["payload_sha256"] == sha256
    assert repeated["status"] == live["status"] and repeated["created_count"] == 0
    assert list(db.scalars(select(MacroObservation))) == []


def test_missing_or_rejected_series_creates_only_failed_run(client, db, configured, monkeypatch):
    from app.providers.fred_provider import FredRequestRejected

    def rejected(*_args):
        raise FredRequestRejected("FRED rejected the requested series or window.")
    monkeypatch.setattr(FredProvider, "_request", rejected)
    response = client.post("/api/source-adapters/fred-vintage", json=mock_request())
    assert response.status_code == 422 and response.json()["errors"][0]["code"] == "FRED_VINTAGE_REJECTED"
    assert db.scalars(select(ProcessingRun)).one().status == "failed"
    assert list(db.scalars(select(RawDocument))) == []


def test_backdated_regime_cannot_read_current_import_or_later_manual_input(client, db):
    from datetime import UTC, datetime, timedelta
    from app.models.market_regime import MarketRegimeScore
    from app.models.market_regime_input import MarketRegimeInput

    retrospective = date.today() - timedelta(days=3)
    day = datetime.combine(retrospective, datetime.min.time(), UTC)
    db.add_all([
        MarketRegimeInput(metric_name="macro", value=25, as_of_date=retrospective, input_type="provider",
            source_name="FRED", source_record_type="macro_observation", source_record_id=884,
            methodology="Mock Data ordinary index", created_at=day),
        MarketRegimeInput(metric_name="options", value=14, as_of_date=retrospective, input_type="manual",
            source_name="Mock Data contemporary journal", methodology="Mock Data dated methodology", created_at=day),
        MarketRegimeInput(metric_name="liquidity", value=90, as_of_date=retrospective, input_type="manual",
            source_name="Mock Data later worksheet", methodology="Mock Data later annotation",
            created_at=day + timedelta(days=2)),
    ])
    db.commit()
    current = client.get("/market-regime/current").json()["data"]
    assert current["id"] and current["macro_score"] == 25 and current["liquidity_score"] == 90
    before = list(db.scalars(select(MarketRegimeScore.id)))
    for _ in range(2):
        history = client.get("/market-regime/current", params={"as_of":retrospective.isoformat()})
        assert history.status_code == 200, history.text
        score = history.json()["data"]
        assert score["id"] is None and score["score_date"] == retrospective.isoformat()
        assert score["macro_score"] is None and score["liquidity_score"] is None and score["options_score"] == 14
        assert score["calculation_status"] == "blocked" and any("release vintages" in w for w in score["warnings"])
    assert list(db.scalars(select(MarketRegimeScore.id))) == before
    future = client.get("/market-regime/current", params={"as_of":(date.today() + timedelta(days=1)).isoformat()})
    assert future.status_code == 422 and future.json()["errors"][0]["code"] == "REGIME_FUTURE_DATE"


def test_transport_outage_keeps_only_confirmed_pages(client, db, configured, monkeypatch):
    from app.providers.fred_provider import FredTransportUnavailable

    def transport(self, endpoint, params):
        if endpoint == "series":
            return basis(params["realtime_start"])
        if params["offset"]:
            raise FredTransportUnavailable("Temporary provider outage")
        return {"count":2,"observations":[{"date":"2024-04-01","value":"0","realtime_start":"2024-04-16","realtime_end":"2024-05-11"}]}
    monkeypatch.setattr(FredProvider,"_request",transport)
    result = client.post("/api/source-adapters/fred-vintage",json=mock_request()).json()["data"]
    assert result["status"] == "partial" and "VINTAGE_PAGE_FETCH_INTERRUPTED" in result["warnings"]
    assert result["details"]["numeric_count"] == 1 and result["details"]["expected_count"] == 2
    assert not result["details"]["pages_complete"] and db.get(ProcessingRun,result["processing_run_id"]).status == "partial_success"
    def unavailable(*_args):
        raise FredTransportUnavailable("Temporary provider outage")
    monkeypatch.setattr(FredProvider, "_request", unavailable)
    outage = client.post("/api/source-adapters/fred-vintage", json=mock_request())
    assert outage.status_code == 503 and outage.json()["errors"][0]["code"] == "FRED_VINTAGE_UNAVAILABLE"
    assert len(list(db.scalars(select(RawDocument)))) == 1
