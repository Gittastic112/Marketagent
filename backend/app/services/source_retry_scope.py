"""Match a source failure to a later completed attempt with the same recorded request scope."""
import hashlib
import json

from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.orm import aliased

from app.models import ProcessingRun
from app.services.fred_revision_review import review_for_run
from app.services.processing_run_visibility import visible_processing_run_filter


def retry_scope(kind: str, request) -> str:
    payload = json.dumps([kind, request], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def _same_request(failed, later):
    left, right = failed.metadata_json, later.metadata_json

    def matches(*keys):
        return and_(*(left[key].as_string().is_not_distinct_from(right[key].as_string()) for key in keys))

    old_scope = left["retry_scope_sha256"].as_string()
    new_scope = right["retry_scope_sha256"].as_string()
    legacy = or_(
        and_(failed.run_type.in_(("sec_xbrl_extraction", "fundamentals_ingestion")), failed.company_id.is_not(None),
             left["provider"].as_string() == "SEC companyfacts", matches("provider")),
        and_(failed.run_type == "sec_filing_ingestion", failed.company_id.is_not(None),
             left["provider"].as_string() == "SEC submissions", matches("provider", "forms", "limit")),
        and_(failed.run_type == "sec_ingestion", failed.source_id.is_not(None), failed.company_id.is_not(None),
             left["mode"].as_string() == "recent", matches("mode", "form_types", "filing_year", "limit", "download_text")),
        and_(failed.run_type == "fred_ingestion", left["series_id"].as_string().is_not(None), matches("series_id")),
        and_(failed.run_type == "provider_connectivity_probe", left["is_mock"].as_boolean().is_(False),
             matches("identity", "is_mock"), or_(
                 and_(failed.source_type == "sec", left["identity"].as_string().is_not(None)),
                 # This probe always requests one DGS10 observation. Require its success receipt to confirm the series.
                 and_(failed.source_type == "fred", right["evidence"]["series_id"].as_string() == "DGS10"))),
        and_(failed.run_type.in_(("market_data_ingestion", "market_quote_ingestion")), failed.company_id.is_not(None),
             left["provider"].as_string().is_not(None), matches("provider", "days")),
        and_(left["requested_scope"].as_string().is_not(None), matches("requested_scope", "provider")),
        # Never infer equivalence of old manual filing batches or RSS overrides from an issuer/source ID.
        and_(failed.run_type.not_in(("sec_ingestion", "rss_ingestion")), failed.source_id.is_not(None),
             cast(left, String).is_not_distinct_from(cast(right, String))),
    )
    return or_(and_(old_scope.is_not(None), old_scope == new_scope),
               and_(old_scope.is_(None), new_scope.is_(None), legacy))


def pending_source_failure(db, user_id, captured, *, include_shared_macro=True):
    failed = ProcessingRun
    later = aliased(ProcessingRun)
    recovery = select(later.id).where(
        later.run_type == failed.run_type, later.source_type == failed.source_type,
        later.company_id.is_not_distinct_from(failed.company_id), later.source_id.is_not_distinct_from(failed.source_id),
        visible_processing_run_filter(user_id, later),
        *(later.metadata_json[k].as_string().is_not_distinct_from(failed.metadata_json[k].as_string())
          for k in ("user_id", "portfolio_id", "schedule_id", "brief_source_id")),
        later.metadata_json["parent_run_id"].as_string().is_(None) == failed.metadata_json["parent_run_id"].as_string().is_(None),
        later.status.in_(("success", "completed")), later.error_count == 0,
        later.finished_at <= captured, later.finished_at >= later.started_at,
        later.started_at >= func.coalesce(failed.finished_at, failed.started_at),
        or_(later.started_at > failed.started_at, and_(later.started_at == failed.started_at, later.id > failed.id)),
        _same_request(failed, later),
    ).correlate(failed).exists()
    review_filter = ~recovery
    if include_shared_macro:
        candidates = db.scalars(select(ProcessingRun).where(
            visible_processing_run_filter(user_id), ProcessingRun.run_type == "fred_ingestion",
            ProcessingRun.metadata_json["series_id"].as_string() == "NFCI",
            ProcessingRun.error_count > 0, ProcessingRun.finished_at <= captured))
        reviewed_ids, pending_ids = [], []
        for candidate in candidates:
            review = review_for_run(candidate, as_of=captured)
            if review and review["clears_pending"]:
                reviewed_ids.append(candidate.id)
            elif review and review["pending_count"]:
                # Success on a later window cannot dispose of this observation.
                pending_ids.append(candidate.id)
        review_filter = and_(failed.id.not_in(reviewed_ids), or_(~recovery, failed.id.in_(pending_ids)))
    return and_(
        visible_processing_run_filter(user_id),
        or_(failed.source_type.in_(("sec", "rss", "fred", "market_data")),
            and_(failed.source_type == "macro", failed.run_type == "fred_ingestion"),
            failed.run_type.in_(("market_data_ingestion", "market_quote_ingestion"))),
        or_(failed.status.in_(("failed", "error", "partial", "partial_success", "completed_with_errors")),
            and_(failed.status.in_(("success", "completed")), failed.error_count > 0)),
        or_(failed.finished_at.is_(None), failed.finished_at <= captured), review_filter,
    )
