from uuid import uuid4

from sqlalchemy import func, select

from app.models.dcf import DcfAssumptionSet, DcfDecisionLog
from test_assumption_version_integrity import saved, basis


def proposal(client, db):
    model, old = saved(client, db)
    request = {**basis(old), "cash": 5, "minority_interests": 0, "preferred_stock": 0,
        "employee_options_value": 0, "valuation_date": "2026-11-12"}
    return model, old, request


def test_preview_is_deterministic_read_only_and_saves_exactly_once(client, db_session):
    model, old, request = proposal(client, db_session)
    url = f"/valuation-models/{model.id}/assumptions"
    before = db_session.scalar(select(func.count()).select_from(DcfAssumptionSet))
    response = client.post(url + "/preview", json=request)
    assert response.status_code == 200, response.text
    preview = response.json()["data"]
    assert preview["ready"] and preview["proposed_output"]
    assert preview["preview_hash"] == client.post(url + "/preview", json=request).json()["data"]["preview_hash"]
    assert {r["field"] for r in preview["changes"]} >= {"cash"}
    assert db_session.scalar(select(func.count()).select_from(DcfAssumptionSet)) == before
    command = {**request, "preview_hash": preview["preview_hash"], "submission_id": str(uuid4()),
        "change_reason": "Mock Data reviewed source change"}
    first = client.post(url, json=command)
    assert first.status_code == 201, first.text
    second = client.post(url, json=command)
    assert second.status_code == 201 and second.json()["data"]["id"] == first.json()["data"]["id"]
    assert db_session.scalar(select(func.count()).select_from(DcfAssumptionSet)) == before + 1
    assert db_session.get(DcfAssumptionSet, old["id"]).cash == 0
    assert first.json()["data"]["outputs"]["equity_value"] == preview["proposed_output"]["equity_value"]
    receipt = client.get(f"/valuation-models/{model.id}/version-receipts").json()["data"][0]
    assert receipt["valuation_date"] == "2026-11-12" and receipt["previous_assumption_set_id"] == old["id"]
    assert client.post(url, json={**command, "cash": 6}).status_code == 409


def test_preview_change_and_missing_shares_fail_without_writes(client, db_session):
    model, _, request = proposal(client, db_session)
    url = f"/valuation-models/{model.id}/assumptions"
    preview = client.post(url + "/preview", json=request).json()["data"]
    command = {**request, "cash": 7, "preview_hash": preview["preview_hash"],
        "submission_id": str(uuid4()), "change_reason": "Mock Data reason"}
    assert client.post(url, json=command).status_code == 409
    missing = client.post(url + "/preview", json={**request, "diluted_shares": None}).json()["data"]
    assert not missing["ready"] and "diluted_shares" in missing["missing_fields"]
    assert missing["proposed_output"] is None
    assert client.post(url, json={**request, "diluted_shares": None}).status_code == 422
    assert db_session.scalar(select(func.count()).select_from(DcfDecisionLog)) == 0


def test_preview_rejects_other_owner_and_stale_basis(client, db_session):
    model, old, request = proposal(client, db_session)
    url = f"/valuation-models/{model.id}/assumptions/preview"
    assert client.post(f"/valuation-models/999999/assumptions/preview", json=request).status_code == 404
    row = db_session.get(DcfAssumptionSet, old["id"]); row.is_stale = True; db_session.commit()
    assert client.post(url, json=request).status_code == 409


def test_financial_impact_uses_only_eligible_dated_revisions_and_never_writes(client, db):
    from datetime import UTC, datetime
    import pytest
    from test_first_valuation import prepared, counts, fact
    from app.models import FinancialExtractionCandidate, ValuationModel
    base, cmd, company, source, ref = prepared(client, db)
    preview = client.post(base+"/preview", json=cmd).json()["data"]
    frozen = dict(**cmd, preview_hash=preview["preview_hash"], submission_id=str(uuid4()), reason="Reviewed the filing")
    saved = client.post(base+"/confirm", json=frozen).json()["data"]
    model = db.scalar(select(ValuationModel))
    url = f"/valuation-models/{model.id}/financial-impact"
    assert client.get(url).json()["data"]["status"] == "unchanged"
    revision = fact(db, company, source, 110, datetime(2026, 11, 14, tzinfo=UTC), "revised",
                    accounting_basis="us-gaap", consolidation_scope="consolidated")
    db.commit()
    before = counts(db)
    result = client.get(url).json()["data"]
    assert result["status"] == "preview", result
    assert result["assumption_set_id"] == saved["assumption_set_id"]
    assert result["inputs"][0]["revision_id"] == revision.id
    assert result["inputs"][0]["proposed"] == 110_000_000
    assert result["inputs"][0]["claim_type"] == "Mock Data"
    assert result["per_share_change"] == pytest.approx(1.5)
    assert result["proposed"] == pytest.approx(15)
    assert counts(db) == before
    assert db.get(DcfAssumptionSet, saved["assumption_set_id"]).starting_revenue == 100_000_000
    db.get(FinancialExtractionCandidate, revision.financial_candidate_id).review_status = "needs_review"
    db.commit()
    assert client.get(url).json()["data"]["proposed"] is None
    model.user_id = "different-user"
    db.commit()
    assert client.get(url).status_code == 404


def test_financial_impact_does_not_refresh_stale_model(client, db_session):
    model, old, _ = proposal(client, db_session)
    url = f"/valuation-models/{model.id}/financial-impact"
    assert client.get(url).json()["data"]["proposed"] is None
    row = db_session.get(DcfAssumptionSet, old["id"])
    row.is_stale = True
    db_session.commit()
    result = client.get(url).json()["data"]
    assert result["status"] == "held" and result["per_share_change"] is None
    db_session.refresh(row)
    assert row.is_stale


def test_sourced_change_rechecks_basis_and_writes_only_confirmed_version(client, db):
    from datetime import UTC, datetime
    import pytest
    from app.models import FinancialExtractionCandidate, ValuationModel
    from test_first_valuation import prepared, counts, fact
    base, cmd, company, source, _ = prepared(client, db)
    first = client.post(base+"/preview",json=cmd).json()["data"]
    client.post(base+"/confirm",json=dict(cmd,preview_hash=first["preview_hash"],
        submission_id=str(uuid4()),reason="Mock Data reviewed filing")).raise_for_status()
    model = db.scalar(select(ValuationModel))
    url = f"/valuation-models/{model.id}"
    updated = fact(db,company,source,110,datetime(2026,11,14,tzinfo=UTC),"replacement",
        accounting_basis="us-gaap", consolidation_scope="consolidated")
    db.commit()
    before = counts(db)
    report = client.get(url+"/input-review").json()["data"]
    assert len(report["checklist"]) == 39
    assert len(report["comparisons"]) == 4
    assert all(row["difference"] is None and not row["fact_ids"] for row in report["comparisons"])
    assert report["open_count"] == sum(row["status"] != "recorded_with_source" for row in report["checklist"])
    entry = next(row for row in report["fields"] if row["field"] == "starting_revenue")
    assert entry["eligible"] and entry["revision_id"] == updated.id
    ref = dict(kind="source_fact_revision",target_field="starting_revenue",id=updated.id)
    request = dict(base_assumption_set_id=report["base_id"],base_assumption_set_updated_at=report["updated_at"],
                   valuation_date=report["as_of"],selected_revisions=[ref])
    endpoint = url+"/assumptions"
    assert client.post(endpoint,json=request).status_code == 409
    assert client.post(endpoint+"/preview",json=dict(request,wacc_start=0.04)).status_code == 422
    assert client.post(endpoint+"/preview",json=dict(request,selected_revisions=[ref,ref])).status_code == 422
    assert client.post(endpoint+"/preview",json=dict(request,selected_revisions=[dict(ref,target_field="debt")])).status_code == 409
    preview = client.post(endpoint+"/preview",json=request).json()["data"]
    bridge = preview["bridge"]
    assert bridge["total"] == pytest.approx(1.5)
    assert bridge["drivers"][0]["change"] == pytest.approx(bridge["total"]) and bridge["interaction"] == 0
    assert counts(db) == before
    payload = dict(request,preview_hash=preview["preview_hash"],submission_id=str(uuid4()),
                   change_reason="Review new revenue against the prior annual report")
    row = db.get(FinancialExtractionCandidate,updated.financial_candidate_id)
    row.review_status = "needs_review"
    db.commit()
    assert client.post(endpoint, json=payload).status_code == 409
    assert counts(db) == before
    row.review_status = "promoted"
    db.commit()
    saved = client.post(endpoint,json=payload)
    assert saved.status_code == 201, saved.text
    again = client.post(endpoint,json=payload)
    assert again.json()["data"]["id"] == saved.json()["data"]["id"]
    assert client.post(endpoint,json=dict(payload,submission_id=str(uuid4()))).status_code == 409
    receipt = client.get(url+"/version-receipts").json()["data"][0]
    assert receipt["sources"][0]["ref"] == ref and receipt["bridge"] == bridge
    assert db.get(DcfAssumptionSet,report["base_id"]).starting_revenue == 100_000_000
    model.user_id = "different-user"
    db.commit()
    assert client.get(url+"/input-review").status_code == 404
