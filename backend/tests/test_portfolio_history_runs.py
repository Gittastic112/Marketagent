"""Mock Data. Source inputs come through dated transactions, price marks and saved snapshots."""

from datetime import datetime, UTC
from uuid import uuid4

import pytest
from sqlalchemy import select
from app.api.dependencies import get_current_user
from app.main import app
from app.models import MarketPrice, ProcessingRun
from app.services.research_lab.common import digest
from test_portfolio_research_inputs_qualification import DAYS, account, capture, close, inputs, issuer, trade


def context(client, db):
    port = account(client)
    co = issuer(db)
    trade(client, port, DAYS[0], "deposit", 100)
    trade(client, port, DAYS[0], "buy", 2, company=co, price=10)
    ids = [close(db, co, d, p) for d, p in zip(DAYS, (10, 11, 12))]
    capture(client, port)
    preview = inputs(client, port)
    return port, preview, ids


def request(preview, kind, **changes):
    return {
        "operation": kind,
        "start_date": preview["start_date"],
        "end_date": preview["end_date"],
        "known_at": preview["known_at"],
        "request_key": str(uuid4()),
        "expected_dataset_sha256": preview["input_sha256"],
        **({"decision_date": preview["start_date"]} if kind != "report" else {}),
        **changes,
    }


def submit(client, port, payload):
    return client.post(f"/api/research-lab/portfolio-history/{port}/runs", json=payload)


def check(client, port, payload):
    response = submit(client, port, payload)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_observed_and_hypothetical_results_privacy_and_frozen_preset_replay(client, db):
    port, preview, price_ids = context(client, db)
    assert preview["dataset"] and preview["origin"] == "sample"
    a = check(client, port, request(preview, "allocation"))
    assert a["result"]["outcome"] == "computed" and set(a["result"]["weights"].values()) == {0.5}
    sim = check(client, port, request(preview, "simulation"))
    assert sim["result"]["metrics"]["total_return"] == pytest.approx(0.1)
    assert "annualized_volatility" not in sim["result"]["metrics"]
    payload = request(preview, "report")
    actual = check(client, port, payload)
    assert actual["result"]["metrics"]["total_return"] == pytest.approx(0.04)
    assert len(actual["result"]["composition"]) == 2
    assert float(actual["result"]["composition"][0]["net_investment_result_base"]) == 2
    assert actual["manifest"]["source_assertion"] == "owned_portfolio_history"
    rid = actual["run_id"]
    url = f"/api/research-lab/runs/{rid}"
    export = client.get(url + "/export").json()
    assert digest(export["input"]) == actual["manifest"]["input_sha256"]
    assert digest(export["result"]) == actual["manifest"]["output_sha256"]
    assert digest({k: v for k, v in export.items() if k != "receipt_sha256"}) == actual["receipt_sha256"]
    assert export["input"]["snapshot"]["input_sha256"] == preview["input_sha256"]
    html = client.get(url + "/report.html").text
    assert (
        "Recorded sample portfolio NAV" in html
        and "Opening holdings" in html
        and "Hypothetical wealth index" not in html
    )
    assert check(client, port, payload)["run_id"] == rid
    assert (
        submit(
            client, port, {**payload, "operation": "simulation", "decision_date": preview["start_date"]}
        ).status_code
        == 409
    )
    preset = client.post(
        "/api/research-lab/presets",
        json={
            "name": "Mock Data account history",
            "run_id": rid,
            "input_sha256": actual["manifest"]["input_sha256"],
        },
    )
    assert preset.status_code == 200, preset.text
    db.get(MarketPrice, price_ids[1]).price = 99
    db.commit()
    changed = submit(client, port, {**payload, "request_key": str(uuid4())})
    assert changed.status_code == 409 and "PORTFOLIO_RESEARCH_INPUT_CHANGED" in changed.text
    assert check(client, port, payload)["run_id"] == rid
    replay = client.post(
        f"/api/research-lab/presets/{preset.json()['data']['id']}/replay",
        json={"input_sha256": actual["manifest"]["input_sha256"], "request_key": str(uuid4())},
    )
    assert replay.status_code == 200, replay.text
    replayed = replay.json()["data"]
    assert replayed["manifest"]["input_sha256"] == actual["manifest"]["input_sha256"]
    assert (
        replayed["replay"]["output_matches"] is True
        and replayed["result"]["dataset_sha256"] == preview["input_sha256"]
    )
    app.dependency_overrides[get_current_user] = lambda: {"id": "unrelated-owner"}
    assert submit(client, port, payload).status_code == 404 and client.get(url + "/export").status_code == 404
    assert client.get("/api/research-lab/presets").json()["data"] == []


def test_membership_change_holds_matrix_reports_actual_nav_and_rejects_future_decision(client, db):
    port = account(client)
    old, new = issuer(db, "TESTOLD"), issuer(db, "TESTNEW")
    trade(client, port, DAYS[0], "deposit", 100)
    trade(client, port, DAYS[0], "buy", 5, price=10, company=old)
    trade(client, port, DAYS[1], "sell", 5, price=12, company=old, fees=1)
    trade(client, port, DAYS[1], "buy", 10, price=8, company=new, fees=1)
    for c, days, prices in [(old, DAYS[:2], (10, 12)), (new, DAYS[1:], (8, 9))]:
        for d, p in zip(days, prices):
            close(db, c, d, p)
    capture(client, port)
    pre = inputs(client, port)
    for kind in ("allocation", "simulation"):
        saved = check(client, port, request(pre, kind))
        assert (
            saved["result"]["outcome"] == "held"
            and saved["result"]["hold_reasons"]
            and "weights" not in saved["result"]
        )
        assert (
            "Withheld calculation" in client.get(f"/api/research-lab/runs/{saved['run_id']}/report.html").text
        )
    actual = check(client, port, request(pre, "report"))["result"]
    assert actual["outcome"] == "computed" and actual["metrics"]["total_return"] == pytest.approx(0.18)
    assert actual["composition"][0]["asset_pnl_attribution"] is None
    assert {a["ticker"] for a in actual["composition"][0]["opening_assets"]} != {
        a["ticker"] for a in actual["composition"][1]["opening_assets"]
    }
    assert submit(client, port, request(pre, "simulation", decision_date=pre["end_date"])).status_code == 422
    assert submit(client, port, request(pre, "report", weight_basis="equal_weight")).status_code == 422


def test_retrospective_opening_weights_and_explicit_cost(client, db):
    port, pre, ids = context(client, db)
    assumed = request(pre, "simulation", weight_basis="opening_weights")
    held = check(client, port, assumed)
    assert (
        held["result"]["outcome"] == "held"
        and "OPENING_WEIGHTS_FIRST_OBSERVED_LATER" in held["result"]["hold_reasons"]
    )
    saved = check(
        client,
        port,
        {
            **assumed,
            "request_key": str(uuid4()),
            "allow_retrospective_opening": True,
            "transaction_cost_bps": 10,
        },
    )
    assert saved["result"]["metrics"]["total_return"] == pytest.approx(1.04 * 0.999 - 1)
    assert saved["result"]["total_cost_in_initial_wealth_units"] == pytest.approx(0.001)


def test_abandoned_reservation_reuses_frozen_inputs_after_source_drift(client, db):
    from datetime import timedelta

    port, pre, ids = context(client, db)
    payload = request(pre, "report")
    original = check(client, port, payload)
    row = db.get(ProcessingRun, original["run_id"])
    row.status = "running"
    row.finished_at = None
    row.started_at = datetime.now(UTC) - timedelta(minutes=10)
    row.metadata_json = {k: v for k, v in row.metadata_json.items() if k != "research_result"}
    db.get(MarketPrice, ids[1]).price = 35
    db.commit()
    recovered = check(client, port, payload)
    assert recovered["run_id"] == original["run_id"]
    assert recovered["manifest"]["output_sha256"] == original["manifest"]["output_sha256"]
    assert recovered["manifest"]["input_sha256"] == original["manifest"]["input_sha256"]


def test_constrained_opening_allocation_is_feasible_pinned_and_return_independent(client, db):
    port, pre, _ = context(client, db)
    asset = next(a["key"] for a in pre["dataset"]["assets"] if a["key"] != "CASH")
    bounds = {asset: {"max_weight": 0.3}}
    payload = request(pre, "allocation", asset_bounds=bounds)
    saved = check(client, port, payload)
    assert saved["result"]["weights"] == pytest.approx({asset: 0.3, "CASH": 0.7})
    assert saved["result"]["unconstrained_weights"] == {asset: 0.5, "CASH": 0.5}
    exp = client.get(f"/api/research-lab/runs/{saved['run_id']}/export").json()
    assert exp["input"]["selection"]["asset_bounds"][asset] == {"min_weight": 0, "max_weight": 0.3}
    preset = client.post(
        "/api/research-lab/presets",
        json={
            "name": "Mock Data cap",
            "run_id": saved["run_id"],
            "input_sha256": saved["manifest"]["input_sha256"],
        },
    ).json()["data"]
    replay = client.post(
        f"/api/research-lab/presets/{preset['id']}/replay",
        json={"input_sha256": saved["manifest"]["input_sha256"]},
    ).json()["data"]
    assert replay["replay"]["output_matches"] and replay["result"]["weights"] == saved["result"]["weights"]
    for limits, reason in [
        ({asset: {"max_weight": 0.2}, "CASH": {"max_weight": 0.3}}, "ALLOCATION_BOUNDS_INFEASIBLE"),
        ({asset: {"min_weight": 0.7, "max_weight": 0.4}}, "ALLOCATION_BOUNDS_INFEASIBLE"),
        ({"EXITED.SECURITY": {"max_weight": 0.4}}, "ALLOCATION_BOUND_ASSET_NOT_IN_OPENING_ROSTER"),
    ]:
        held = check(client, port, request(pre, "allocation", asset_bounds=limits))
        assert held["result"]["outcome"] == "held" and reason in held["result"]["hold_reasons"]
        assert "weights" not in held["result"]
    assert submit(client, port, request(pre, "simulation", asset_bounds=bounds)).status_code == 422
