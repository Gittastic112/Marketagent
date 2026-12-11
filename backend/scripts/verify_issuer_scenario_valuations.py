"""Replay the four-company first-valuation receipt against a disposable in-memory database.

Run from the repository root with backend on PYTHONPATH. The checked-in receipt
contains only public financial evidence and explicitly identified scenario choices.
No installed database connection or external provider is used.
"""
import argparse
import json
import logging
import math
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import Date, DateTime, create_engine, event, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Source, User
from app.models.dcf import DcfAssumptionSet, DcfDecisionLog, DcfOutput, ValuationModel


RECEIPT = Path("data/reviews/issuer-valuation-scenarios-20261206.json")
OWNER = "isolated-scenario-review"
PUBLIC_TABLES = ("companies", "raw_documents", "financial_extraction_candidates", "source_fact_revisions")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def seed(engine, rows):
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id=OWNER, name="Isolated scenario reviewer", email="reviewer@example.invalid"))
        session.add(Source(id=2, name="SEC EDGAR", source_type="sec", base_url="https://www.sec.gov/"))
        session.flush()
        for table_name in PUBLIC_TABLES:
            table = Base.metadata.tables[table_name]
            for record in rows[table_name]:
                converted = dict(record)
                for key, value in record.items():
                    if value is not None and isinstance(table.c[key].type, DateTime):
                        converted[key] = datetime.fromisoformat(value)
                    elif value is not None and isinstance(table.c[key].type, Date):
                        converted[key] = date.fromisoformat(value)
                session.execute(table.insert().values(**converted))
        session.commit()


def decimal(value):
    return Decimal(str(value))


def reference(inputs, revenue, *, terminal_rate=None, terminal_growth=None):
    """Independent annual cash flows, two-stage discount schedule and equity bridge."""
    n = int(inputs["projection_years_count"])
    growth = inputs["revenue_growth_years_json"]
    start_margin, target_margin, tax, turnover, start_rate, end_rate, stable_growth, roic = (
        decimal(inputs[k]) for k in ("current_operating_margin", "target_operating_margin", "tax_rate",
        "sales_to_capital_ratio", "wacc_start", "wacc_terminal", "terminal_growth_rate", "terminal_roic"))
    end_rate = decimal(terminal_rate) if terminal_rate is not None else end_rate
    stable_growth = decimal(terminal_growth) if terminal_growth is not None else stable_growth
    revenues, factor, flows = [decimal(revenue)], Decimal(1), []
    for year in range(1, n + 1):
        sales = revenues[-1] * (1 + decimal(growth[str(year)]))
        margin = start_margin + (target_margin - start_margin) * year / n
        investment = (sales - revenues[-1]) / turnover
        cash_flow = sales * margin * (1 - tax) - investment
        rate = start_rate + (end_rate - start_rate) * max(0, 2 * year - n) / n
        factor *= 1 + rate
        flows.append({"revenue": sales, "reinvestment": investment, "fcff": cash_flow, "pv_fcff": cash_flow / factor})
        revenues.append(sales)
    terminal_cash = revenues[-1] * (1 + stable_growth) * target_margin * (1 - tax) * (1 - stable_growth / roic)
    terminal = terminal_cash / (end_rate - stable_growth)
    discounted_flows = sum(row["pv_fcff"] for row in flows)
    enterprise = discounted_flows + terminal / factor
    claims = sum(decimal(inputs[k]) for k in ("debt", "operating_leases", "minority_interests",
                                               "preferred_stock", "employee_options_value"))
    equity = enterprise + decimal(inputs["cash"]) + decimal(inputs["cross_holdings"]) - claims
    return flows, {"sum_pv_fcff": discounted_flows, "terminal_value": terminal,
                   "pv_terminal_value": terminal / factor, "enterprise_value": enterprise,
                   "equity_value": equity, "intrinsic_value_per_share": equity / decimal(inputs["diluted_shares"])}


def matched(actual, expected, key):
    require(isinstance(actual, (int, float)) and math.isclose(actual, float(expected), rel_tol=1e-11, abs_tol=1e-7),
            f"{key} differs from independent calculation: {actual}, expected {expected}")


def checked(client, method, url, payload=None, status=200):
    reply = client.request(method, url, json=payload)
    require(reply.status_code == status, f"{method} {url} returned {reply.status_code}: {reply.text[:900]}")
    return reply.json()["data"]


def saved_counts(engine):
    with Session(engine) as session:
        return [session.scalar(select(func.count()).select_from(model)) for model in
                (ValuationModel, DcfAssumptionSet, DcfOutput, DcfDecisionLog)]


def verify_next_version(client, model, initial_version, comparison, inputs, revenue, source_ref, cutoff):
    path = model + "/assumptions"
    first, = checked(client, "GET", path)
    target = inputs["target_operating_margin"] + 0.01
    edit = {"base_assumption_set_id": first["id"], "base_assumption_set_updated_at": first["updated_at"],
            "valuation_date": cutoff, "target_operating_margin": target}
    preview = checked(client, "POST", path + "/preview", edit)
    require(preview["ready"] and preview["financial_scenario"] == comparison, "Version lost its scenario")
    require(client.post(path + "/preview", json={**edit, "debt": inputs["debt"] + 1}).status_code == 409,
            "Unexplained financing change should require a revised financial scenario")
    command = {**edit, "submission_id": str(uuid4()), "preview_hash": preview["preview_hash"],
               "change_reason": "Test a terminal operating margin one percentage point higher, keeping financing fixed."}
    saved = checked(client, "POST", path, command, 201)
    again = checked(client, "POST", path, command, 201)
    require(saved["id"] == again["id"], "Version retry did not recover the same assumptions")
    archive = checked(client, "GET", f"{path}/{saved['id']}/export")
    old = checked(client, "GET", initial_version + "/export")
    require(archive["financial_scenario"] == old["financial_scenario"] == comparison, "Export lost the dated bridge")
    require(old["saved_version"]["target_operating_margin"] == inputs["target_operating_margin"], "First version changed")
    versions = checked(client, "GET", path)
    receipts = checked(client, "GET", model + "/version-receipts")
    require(len(versions) == len(receipts) == 2 and all(row["sources"][0]["ref"] == source_ref for row in receipts),
            "Version chain lost a source or created extra versions")
    _, expected = reference({**inputs, "target_operating_margin": target}, revenue)
    for key, value in expected.items():
        matched(archive["saved_version"]["outputs"][key], value, key)
    return {"version": saved["id"], "margin_change_percentage_points": 1, "unchanged_conditional_inputs": len(comparison["rows"]),
            "saved_retry_replayed": True, "unexplained_debt_edit_rejected": True,
            "prior_version_preserved": True, "reconciled_enterprise_value_usd": float(expected["enterprise_value"])}


def row_matches_source(row, submitted):
    conditional = row["scenario"]
    return (row["period_end"] == submitted["period_end"] and conditional["unit"] == submitted["unit"]
            and conditional["provenance"] == submitted["provenance"])


def verify_company(client, engine, ticker, case):
    counts = saved_counts(engine)
    scenario = case["financial_scenario"]
    cutoff = scenario["valuation_date"]
    name = ticker + " conditional FCFF scenario"
    draft = checked(client, "POST", f"/companies/{case['company_id']}/valuation-drafts", {}, 201)
    base = f"/valuation-drafts/{draft['id']}"
    assumptions = case["assumptions"]
    updated = checked(client, "PATCH", base, {"expected_updated_at": draft["updated_at"],
                      "assumptions_patch": assumptions, "reviewed_fields": sorted(assumptions)})
    selection = {"kind": "source_fact_revision", "id": case["revenue_revision"], "target_field": "starting_revenue"}
    attached = checked(client, "PUT", base + "/source-proposal", {"expected_updated_at": updated["updated_at"],
                       "valuation_date": cutoff, "selections": [selection]})
    command = {"name": name, "description": case["forecast_basis"], "model_type": "fcff_dcf",
               "expected_updated_at": attached["updated_at"], "valuation_date": cutoff}
    strict = checked(client, "POST", base + "/preview", command)
    require(not strict["ready"] and strict["proposed_output"] is None and strict["blockers"], "Strict preview must withhold")
    require(strict["sources"][0]["status"] == "eligible", "Reviewed revenue binding must be eligible")
    command["financial_scenario"] = scenario
    preview = checked(client, "POST", base + "/preview", command)
    require(preview["ready"], f"{ticker} conditional preview blocked: {preview['blockers']}")
    comparison = preview["financial_scenario"]
    by_field = {row["target_field"]: row for row in comparison["rows"]}
    require(by_field["debt"]["historical"]["status"] == "withheld", "Historical debt incorrectly released")
    inputs = dict(assumptions)
    for item in scenario["inputs"]:
        field = item["target_field"]
        conditional = by_field[field]["scenario"]
        require(conditional["status"] == "conditional" and conditional["claim_type"] == "User Assumption"
                and row_matches_source(by_field[field], item)
                and conditional["value"] == item["value"] and conditional["basis"] == item["basis"]
                and conditional["evidence_date"] == item["evidence_date"] and not conditional["uses_later_evidence"],
                f"Conditional evidence changed for {field}")
        inputs[field] = item["value"]
    revenue = case["observations"]["revenue"]["val"]
    matched(preview["assumptions"]["starting_revenue"], revenue, "starting_revenue")
    for key in ("wacc_start", "sales_to_capital_ratio", "tax_rate", "terminal_roic", "revenue_growth_years_json"):
        require(updated["provenance_json"][key]["claim_type"] == "User Assumption", f"Unsupported forecast classification: {key}")
    flows, expected = reference(inputs, revenue)
    for key, value in expected.items():
        if key in preview["proposed_output"]:
            matched(preview["proposed_output"][key], value, key)
    require(saved_counts(engine) == counts, "Preview wrote valuation records")
    confirm = {**command, "preview_hash": preview["preview_hash"], "submission_id": str(uuid4()),
               "reason": "Qualified the dated source, operating assumptions and conditional financing bridge."}
    saved = checked(client, "POST", base + "/confirm", confirm, 201)
    retry = checked(client, "POST", base + "/confirm", confirm)
    require(retry["replayed"] and retry["assumption_set_id"] == saved["assumption_set_id"], "Retry changed saved version")
    require(saved_counts(engine) == [i + 1 for i in counts], "First save/retry created unexpected records")
    model = f"/valuation-models/{saved['model_id']}"
    version = f"{model}/assumptions/{saved['assumption_set_id']}"
    require(checked(client, "GET", model)["name"] == name, "Saved model did not reopen")
    outputs = checked(client, "GET", version + "/results")
    projections = checked(client, "GET", version + "/forecast")
    require(len(projections) == len(flows), "Projection count mismatch")
    for row, independent in zip(sorted(projections, key=lambda r: r["year_index"]), flows):
        for key, value in independent.items():
            matched(row[key], value, key)
    for key, value in expected.items():
        matched(outputs[key], value, key)
    tables = checked(client, "GET", version + "/sensitivity")
    table = next(row for row in tables if row["table_type"] == "wacc_vs_terminal_growth")
    grid_cells = 0
    for rate in table["y_axis_json"]["values"]:
        for growth in table["x_axis_json"]["values"]:
            _, cell = reference(inputs, revenue, terminal_rate=rate, terminal_growth=growth)
            observed = table["values_json"][str(round(rate, 4))][str(round(growth, 4))]
            matched(observed, cell["intrinsic_value_per_share"], "WACC/terminal growth sensitivity")
            grid_cells += 1
    require(grid_cells == 25, "Expected a complete five-by-five sensitivity grid")
    receipts = checked(client, "GET", model + "/version-receipts")
    export = checked(client, "GET", version + "/export")
    require(receipts[0]["financial_scenario"] == comparison == export["financial_scenario"],
            "Scenario changed across preview, receipt and export")
    archive = export["saved_version"]
    require(len(archive["projection_years"]) == len(flows) and archive["sensitivity_tables"], "Incomplete export")
    for key, value in expected.items():
        matched(archive["outputs"][key], value, key)
    for key, value in inputs.items():
        require(archive[key] == value, f"Exported assumption changed: {key}")
    revision = verify_next_version(client, model, version, comparison, inputs, revenue, selection, cutoff)
    return {"reviewed_second_version": revision, "strict_status": "withheld", "strict_blockers": strict["blockers"], "eligible_revenue_revision": selection["id"],
            "historical_debt_status": by_field["debt"]["historical"]["status"],
            "conditional_input_count": len(by_field), "saved_model": saved["model_id"],
            "saved_assumption_version": saved["assumption_set_id"], "retry_replayed": True,
            "saved_reopened_exported": True, "independently_checked_projection_years": len(flows),
            "independently_checked_sensitivity_cells": grid_cells,
            "conditional_outputs_usd": {key: float(value) for key, value in expected.items()}}


def run(bundle):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    def only_scratch(connection):
        if connection.engine is not engine:
            raise RuntimeError("Valuation replay refused to use a database outside its isolated scratch engine.")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")
    def database():
        with Session(engine) as session:
            yield session
    event.listen(Engine, "engine_connect", only_scratch)
    try:
        seed(engine, bundle["source_rows"])
        app.dependency_overrides[get_db] = database
        app.dependency_overrides[get_current_user] = lambda: {"id": OWNER}
        with TestClient(app) as client:
            return {ticker: verify_company(client, engine, ticker, case) for ticker, case in bundle["issuers"].items()}
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
        event.remove(Engine, "engine_connect", only_scratch)
        engine.dispose()


if __name__ == "__main__":
    # The application logs to stdout by default. Reserve CLI stdout for its single JSON document.
    for handler in logging.getLogger().handlers:
        if isinstance(handler, logging.StreamHandler) and handler.stream is sys.stdout:
            handler.setStream(sys.stderr)
    for transport in ("httpx", "httpx2"):
        logging.getLogger(transport).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, default=RECEIPT)
    args = parser.parse_args()
    bundle = json.loads(args.receipt.read_text())["source_bundle"]
    print(json.dumps(run(bundle), indent=2, allow_nan=False))
