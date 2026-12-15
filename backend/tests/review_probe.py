"""Read-only acceptance check for the frozen December four-company PostgreSQL test copy."""
import json
from time import perf_counter

from sqlalchemy import select, text

from app.db.session import SessionLocal
from app.models import Company, ValuationModel
from app.schemas.financials import ReviewBatchRequest
from app.services.financial_review_batch import review_batch
from app.services.review_decisions import review_decisions
from app.services.review_queue import build_review_queue


def replay(db):
    db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    if not db.scalar(text("SELECT current_database()")).endswith("_e2e"):
        raise RuntimeError("Use an isolated PostgreSQL replay copy with the _e2e suffix.")
    owner = db.execute(select(ValuationModel.user_id).distinct()).scalar_one()
    legacy = build_review_queue(db, owner, state="needs_review", limit=None)
    ids = {row["identity"] for row in legacy["items"]}
    assert len(ids) == legacy["total"] == 296
    result = {"records": len(ids), "counts": legacy["domain_counts"]}
    for view, limit in [("decisions", 6), ("records", 100)]:
        found, times = [], []
        cursor = None
        page = 1
        while True:
            start = perf_counter()
            data = review_decisions(db, owner, state="needs_review", view=view, limit=limit, page=page, cursor=cursor)
            times.append(round(1000 * (perf_counter() - start)))
            if page == 1:
                assert data["group_total"] == (43 if view == "decisions" else 296)
                assert data["conflict_count"] == 11 and data["source_status"] == "partial"
                assert {"thesis", "conflict", "alert"} <= {group["kind"] for group in data["groups"][:6]}
                result[view + "_view"] = dict(groups=data["group_total"], critical=data["critical_count"],
                    conflicts=data["conflict_count"], status=data["source_status"], page_ms=times)
                if view == "decisions":
                    batches = data["match_batches"]
                    ids_in_batches = [i for b in batches for i in b["candidate_ids"]]
                    assert len(batches) == 4 and len(ids_in_batches) == len(set(ids_in_batches)) == 257
                    for batch in batches:
                        request = ReviewBatchRequest(fingerprint=batch["preview_token"],
                                                     candidate_ids=batch["candidate_ids"])
                        proposal = review_batch(db, batch["company_id"], request=request, user_id=owner, preview=True)
                        assert proposal["candidate_ids"] == sorted(batch["candidate_ids"])
                    result["prepared"] = {"issuers": len(batches), "matches": len(ids_in_batches)}
                cursor = data["cursor"]
            assert cursor == data["cursor"]
            for group in data["groups"]:
                assert len(group["members"]) == group["count"]
                found.extend(row["identity"] for row in group["members"])
            if not data["has_next"]:
                break
            page += 1
            assert page <= len(ids)
        assert set(found) == ids and len(found) == len(ids)
    issuer = db.scalar(select(Company.id).where(Company.ticker == "AAPL"))
    check = review_batch(db, issuer, user_id=owner)
    selection = ReviewBatchRequest(fingerprint=check["fingerprint"],
        candidate_ids=[row["id"] for row in check["items"] if row["eligible"]])
    preview = review_batch(db, issuer, request=selection, user_id=owner, preview=True)
    assert len(preview["candidate_ids"]) == check["matched_count"] == 71
    assert sum(preview["exception_counts"].values()) == check["exception_count"] == 35
    result["selection"] = {"matches": check["matched_count"], "exceptions": preview["exception_counts"]}
    return result


def replay_evidence(db):
    """Compare every frozen candidate with the old triage, including non-pending history."""
    from collections import Counter
    from app.models import FinancialExtractionCandidate as Candidate, FinancialReceipt
    from app.schemas.financial_receipts import EvidenceReport
    from app.services.financial_receipts import evidence_report

    db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    if not db.scalar(text("SELECT current_database()")).endswith("_e2e"):
        raise RuntimeError("Use the isolated evidence copy.")
    owner = db.execute(select(ValuationModel.user_id).distinct()).scalar_one()
    totals = Counter()
    exceptions = Counter()
    checks = Counter()
    next_steps = Counter()
    for issuer in db.scalars(select(Company.id)):
        old = review_batch(db, issuer, user_id=owner, compare=False)
        review = EvidenceReport.model_validate(evidence_report(db, issuer, owner))
        expected = {row["id"]:row["kind"] for row in old["items"]}
        items = {row.id:row for row in review.items}
        assert len(items) == len(review.items)
        assert set(items) == set(db.scalars(select(Candidate.id).where(Candidate.company_id == issuer)))
        assert expected == {row.id:row.kind for row in review.items if row.review_status == "needs_review"}
        assert not any(item.history or item.status == "checked" for item in review.items)
        assert all(c.candidate_id in items for item in review.items for c in item.comparisons)
        checks.update(item.status for item in review.checks)
        totals.update(review.counts)
        next_steps.update(i.next_review for i in review.items)
        for item in review.items:
            if item.kind in ("conflict", "amendment"):
                exceptions[item.kind] += 1
                assert item.reason and item.href
    assert next_steps == {"history":465, "batch":257, "inspect":35}
    assert sum(totals.values()) == 757 and exceptions == {"conflict":11, "amendment":24}
    assert db.scalar(select(FinancialReceipt.id)) is None
    return dict(population=sum(totals.values()), classifications=totals, exceptions=exceptions,
                checks=checks, next_steps=next_steps, suppressed=0, approvals=0)


def replay_models(db):
    """Match all coverage checks and prove the narrow change on the pre-S4 model."""
    from collections import Counter
    from app.services.valuation_bridges import input_review
    from app.services.financial_review_plan import build_financial_review_plan
    from app.services.assumption_versions import preview_assumption_version
    from app.schemas.valuation_inputs import DcfAssumptionVersionWrite
    from app.schemas.valuation_preview import InputReview

    db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    if not db.scalar(text("SELECT current_database()")).endswith("_e2e"):
        raise RuntimeError("Use a disposable PostgreSQL valuation replay copy.")
    model = db.execute(select(ValuationModel)).scalar_one()
    review = InputReview.model_validate(input_review(db, model))
    fields = [field for company in db.scalars(select(Company.id))
              for period in build_financial_review_plan(db, company)["periods"] for field in period["fields"]]
    statuses = Counter(row["status"] for row in fields)
    assert statuses == {"recorded_with_source":106,"missing":48,"candidate_review":2}
    assert all(row["action"] and (row["recorded_source"] or row["status"] != "recorded_with_source")
               for row in fields)
    assert review.proof and review.proof.instant.isoformat() == "2026-09-26"
    assert review.open_count == sum(row.status != "recorded_with_source" for row in review.checklist)
    assert review.comparisons[0].amount == review.proof.amount
    assert review.comparisons[-1].amount == review.debt.amount
    assert review.debt.residual == 0 and review.trade.change is not None
    assert review.trade.change == -review.trade.cash_effect
    selected = [dict(kind="source_fact_revision", target_field=row.field, id=row.revision_id)
                for row in review.fields if row.eligible]
    assert [row["target_field"] for row in selected] == ["cash"]
    proposal = DcfAssumptionVersionWrite(base_assumption_set_id=review.base_id, valuation_date=review.as_of,
        base_assumption_set_updated_at=review.updated_at, selected_revisions=selected)
    preview = preview_assumption_version(db, model, proposal)
    assert preview["ready"] and preview["bridge"]["interaction"] == 0
    return dict(coverage=statuses, context=review.proof.context_id, original=review.proof.fact_id,
                scopes_available=sum(r.amount is not None for r in review.comparisons),
                exact_matches=[r.scope for r in review.comparisons if r.difference == 0],
                movements=sum(r.movement is not None for r in review.comparisons),
                eligible=["cash"], preview_only=True, debt_residual=review.debt.residual, trade_sign_reconciled=True)


if __name__ == "__main__":
    with SessionLocal() as session:
        import sys
        check = replay_models if "--models" in sys.argv else replay_evidence if "--evidence" in sys.argv else replay
        print(json.dumps(check(session)))
