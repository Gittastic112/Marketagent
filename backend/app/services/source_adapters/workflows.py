from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from typing import Callable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Company, DocumentAsset, FinancialExtractionCandidate, RawDocument, Source
from app.models.company_setup import CompanySetupWorkflow
from app.providers.extraction.jobs import ANNUAL_PARSER_VERSION, run_extraction
from app.providers.filings.india_metadata import assert_filing_identity, normalize_india_filing
from app.providers.filings.sec_period_filing import fetch_period_filing
from app.services.sec_ingestion import fetch_sec_filing_text
from app.services.sec_filing_periods import filing_facts_excerpt, select_filing_candidates, validate_filing_context
from app.providers.fred_provider import FredProvider, FredRequestRejected, FredTransportUnavailable
from app.providers.research_sources.errors import SourceAdapterError
from app.providers.research_sources.transcripts import fetch_transcript
from app.schemas.source_adapters import (DocumentExtractionRequest, FredVintageRequest, IndiaFilingsRequest,
    SecFactsAdapterRequest, SourceAdapterResult, TranscriptRequest)
from app.services.processing_runs import fail_processing_run, start_processing_run
from app.services.sec_xbrl_extractor import _payload_snapshot, company_sec_cik, companyfacts_payload_sha256, fetch_company_facts


def _json_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def _company(db: Session, company_id: int) -> Company:
    company = db.scalar(select(Company).where(Company.id == company_id).with_for_update())
    if company is None:
        raise SourceAdapterError("COMPANY_NOT_FOUND", "Company not found.", 404)
    return company


def _source(db: Session, adapter: str, url: str | None) -> Source:
    name = f"Source adapter: {adapter}"
    source = db.scalar(select(Source).where(Source.name == name))
    if source is None:
        try:
            with db.begin_nested():
                source = Source(name=name, source_type="research_adapter", base_url=url, reliability_score=None)
                db.add(source)
                db.flush()
        except IntegrityError:
            source = db.scalar(select(Source).where(Source.name == name))
            if source is None:
                raise
    return source


def _document(db: Session, *, adapter: str, company_id: int | None, record_id: str,
              title: str, kind: str, raw_payload: dict | list, metadata: dict,
              observed_at: datetime, text: str | None = None, url: str | None = None,
              published_at: datetime | None = None) -> tuple[RawDocument, bool]:
    digest = hashlib.sha256(_json_bytes({"record_id": record_id, "payload": raw_payload})).hexdigest()
    payload_sha256 = hashlib.sha256(_json_bytes(raw_payload)).hexdigest()
    identity = f"source-adapter:{adapter}:{company_id}:{digest}"
    # A parser upgrade does not create a new SEC disclosure. Reuse exact legacy
    # snapshots and retain their original parser metadata and review history.
    adapters = (adapter, "edgartools") if adapter == "sec_companyfacts" else (adapter,)
    identities = [f"source-adapter:{name}:{company_id}:{digest}" for name in adapters]
    existing = db.scalar(select(RawDocument).where(RawDocument.content_hash.in_(identities))
                         .order_by(RawDocument.id.desc()).limit(1))
    if existing is not None:
        return existing, False
    previous = db.scalar(select(RawDocument).where(RawDocument.company_id == company_id,
        RawDocument.raw_payload_json["adapter"].as_string().in_(adapters),
        RawDocument.raw_payload_json["provider_record_id"].as_string() == record_id).order_by(RawDocument.id.desc()).limit(1))
    source = _source(db, adapter, url)
    document = RawDocument(company_id=company_id, source_id=source.id, document_type=kind,
        title=title[:500], url=url, published_at=published_at, raw_text=text, content_hash=identity,
        raw_payload_json={**metadata, "source_kind": "source_adapter", "adapter": adapter,
            "provider_record_id": record_id, "payload_sha256": payload_sha256, "observed_at": observed_at.isoformat(),
            "publication_time_known": published_at is not None, "raw_response": raw_payload,
            "supersedes_raw_document_id": previous.id if previous else None})
    try:
        with db.begin_nested():
            db.add(document)
            db.flush()  # Makes retries within the same batch visible with autoflush=False.
    except IntegrityError:
        existing = db.scalar(select(RawDocument).where(RawDocument.content_hash == identity))
        if existing is None:
            raise
        return existing, False
    return document, True


def _audit_request(adapter: str, parameters: dict | None, company: Company | None) -> dict:
    allowed = {
        "sec_issuer_transcript": {"as_of", "overlap_days", "published_before", "replay"},
        "sec_companyfacts": {"as_of", "max_years"},
        "edgartools": {"as_of", "max_years"},
        "sec_filing_period": {"as_of", "filing_period"},
        "camelot": {"adapter", "pages", "document_id"},
        "docling": {"adapter", "pages", "document_id"},
        "marker": {"adapter", "pages", "document_id"},
        "alfred": {"series_id", "as_of", "observation_start", "observation_end", "mode", "max_pages", "replay_document_id"},
        "earningscall": {"provider", "fiscal_year", "fiscal_quarter", "exchange", "level"},
        "fmp": {"provider", "fiscal_year", "fiscal_quarter", "exchange", "level"},
        "india_nse": {"exchange", "record_count"},
        "india_bse": {"exchange", "record_count"},
    }.get(adapter, set())
    context = {"parameters": {key: value for key, value in (parameters or {}).items() if key in allowed}}
    if company is not None:
        context["company_listing"] = {"company_id": company.id, "market": company.market,
            "ticker": company.ticker, "local_symbol": company.local_symbol, "provider_symbol": company.local_symbol or company.ticker,
            "primary_exchange": company.primary_exchange, "currency": company.currency, "cik": company.cik,
            "regulatory_id": company.regulatory_id, "regulatory_id_type": company.regulatory_id_type,
            "isin": company.isin, "figi": company.figi}
        if adapter in {"earningscall", "fmp"}:
            context["company_listing"]["resolved_listing_exchange"] = (parameters or {}).get("exchange") or company.primary_exchange
    encoded = _json_bytes(context)
    if len(encoded) > 8192:
        raise SourceAdapterError("AUDIT_CONTEXT_TOO_LARGE", "Source request context exceeds its supported limit.")
    return json.loads(encoded)  # Freeze the request independently of mutable inputs.


def audited_action(db: Session, *, adapter: str, company_id: int | None, user_id: str,
                   action: Callable[[], SourceAdapterResult], request_context: dict | None = None) -> SourceAdapterResult:
    company = db.get(Company, company_id) if company_id is not None else None
    if company_id is not None and company is None:
        raise SourceAdapterError("COMPANY_NOT_FOUND", "Company not found.", 404)
    run = start_processing_run(db, run_type="source_adapter", source_type="research_adapter",
        company_id=company_id, metadata={"adapter": adapter, "user_id": user_id,
            "request_context": _audit_request(adapter, request_context, company)})
    try:
        result = action()
        useful = bool(result.created_count or result.duplicate_count or result.raw_document_ids or result.candidate_ids)
        if result.status == "partial" and not useful:
            result.status = "unavailable"
        # Evidence can be useful without being new. The generic completion helper
        # treats zero-created partial runs as failed, which is wrong for repeats.
        run.status = {"success": "success", "partial": "partial_success", "unavailable": "failed"}[result.status]
        run.fetched_count, run.created_count = result.fetched_count, result.created_count
        run.skipped_duplicate_count = result.duplicate_count
        run.error_count = int(result.status != "success")
        run.error_details_json = {"errors": result.warnings} if run.error_count else None
        run.metadata_json = {**(run.metadata_json or {}), "raw_document_ids": result.raw_document_ids,
            "candidate_ids": result.candidate_ids, "warnings": result.warnings, "adapter_status": result.status}
        if result.details.get("continued_tables"):
            run.metadata_json = {**run.metadata_json, "continued_tables": result.details["continued_tables"]}
        if adapter == "sec_issuer_transcript":
            run.metadata_json = {**run.metadata_json, "transcript_poll": result.details}
        if adapter == "alfred" and "observation_status" in result.details:
            run.metadata_json = {**run.metadata_json, "vintage_summary": {
                key: result.details.get(key) for key in ("observation_status", "numeric_count", "missing_value_count",
                    "latest_observation_date", "latest_vintage_start", "expected_count", "pages_complete",
                    "output_type", "retrieved_at", "replayed_at", "replay_document_id", "payload_sha256")}}
        run.finished_at = datetime.now(UTC)
        db.commit()
        db.refresh(run)
        result.processing_run_id = run.id
        return result
    except Exception as error:
        db.rollback()
        safe = error if isinstance(error, SourceAdapterError) else SourceAdapterError(
            "SOURCE_ADAPTER_FAILED", "The source adapter could not complete this action.", 502)
        fail_processing_run(db, run, error_type=safe.code, message=str(safe))
        safe.processing_run_id = run.id
        raise safe from None


def intake_india_filings(db: Session, company_id: int, request: IndiaFilingsRequest) -> SourceAdapterResult:
    company = _company(db, company_id)
    if company.market != "IN":
        raise SourceAdapterError("MARKET_MISMATCH", "India filing intake requires an Indian company.")
    symbol = company.local_symbol or company.ticker
    scrip = symbol if symbol.isdigit() and company.primary_exchange in {"BSE", "XBOM"} else (
        company.regulatory_id if company.regulatory_id_type == "BSE_SCRIP_CODE" else None)
    normalized = [normalize_india_filing(request.exchange, row) for row in request.records]
    for item in normalized:
        assert_filing_identity(item, symbol=symbol, isin=company.isin, scrip_code=scrip)
    now, document_ids, created, warnings = datetime.now(UTC), [], 0, set()
    for item in normalized:
        metadata = item.model_dump(mode="json", exclude={"raw_payload"})
        document, is_new = _document(db, adapter=f"india_{request.exchange.lower()}", company_id=company_id,
            record_id=item.provider_record_id, title=item.title, kind=item.document_type, raw_payload=item.raw_payload,
            metadata={"filing_metadata": metadata, "claim_type": "Source Summary", "intake_method": "user_supplied_original_metadata"},
            observed_at=now, url=item.attachment_url, published_at=item.published_at)
        document_ids.append(document.id)
        created += is_new
        warnings.update(item.warnings)
    return SourceAdapterResult(adapter=f"india_{request.exchange.lower()}", raw_document_ids=list(dict.fromkeys(document_ids)),
        fetched_count=len(normalized), created_count=created, duplicate_count=len(normalized) - created,
        observed_at=now, warnings=sorted(warnings), details={"network_requests": 0, "attachments_downloaded": False})


def ingest_transcript(db: Session, company_id: int, request: TranscriptRequest, *, api_key: str | None) -> SourceAdapterResult:
    company = _company(db, company_id)
    exchange = request.exchange or company.primary_exchange
    if request.exchange and company.primary_exchange and request.exchange != company.primary_exchange:
        raise SourceAdapterError("EXCHANGE_MISMATCH", "The requested exchange does not match the selected listing.")
    if request.provider == "fmp" and (company.market != "US" or company.primary_exchange not in {
            "NASDAQ", "NYSE", "AMEX", "NYSEAMERICAN", "XNAS", "XNYS", "XASE"}):
        raise SourceAdapterError("FMP_TRANSCRIPT_LISTING_UNSUPPORTED",
            "FMP transcript intake requires a resolved supported US listing; international ticker mapping is not verified.")
    evidence = fetch_transcript(request=request, symbol=company.local_symbol or company.ticker,
        exchange=exchange, api_key=api_key)
    metadata = evidence.model_dump(mode="json", exclude={"raw_payload", "text"})
    document, created = _document(db, adapter=request.provider, company_id=company_id,
        record_id=evidence.provider_record_id, title=f"{company.ticker} FY{request.fiscal_year} Q{request.fiscal_quarter} earnings transcript",
        kind="earnings_transcript", raw_payload=evidence.raw_payload, metadata={"transcript": metadata, "claim_type": "Source Summary"},
        observed_at=evidence.observed_at, text=evidence.text,
        url="https://earningscall.biz" if request.provider == "earningscall" else "https://financialmodelingprep.com",
        published_at=evidence.published_at)
    return SourceAdapterResult(adapter=request.provider, raw_document_ids=[document.id], fetched_count=1,
        created_count=int(created), duplicate_count=int(not created), observed_at=evidence.observed_at,
        warnings=evidence.warnings, details={"segments": len(evidence.segments), "api_version": evidence.api_version,
                                          "historical_availability": "unknown"})


def _retained_fred_vintage(db: Session, request: FredVintageRequest, user_id: str | None) -> tuple[RawDocument, dict]:
    from app.models import ProcessingRun

    owned = db.scalar(select(ProcessingRun.id).where(
        ProcessingRun.run_type == "source_adapter", ProcessingRun.metadata_json["adapter"].as_string() == "alfred",
        ProcessingRun.metadata_json["user_id"].as_string() == user_id,
        ProcessingRun.metadata_json["raw_document_ids"][0].as_integer() == request.replay_document_id).limit(1)) if user_id else None
    doc = db.get(RawDocument, request.replay_document_id) if owned else None
    if doc is None or doc.company_id is not None or doc.document_type != "macro_vintage":
        raise SourceAdapterError("VINTAGE_SOURCE_NOT_FOUND", "No accessible ALFRED vintage receipt matched.", 404)
    meta = doc.raw_payload_json or {}
    saved = meta.get("request") or {}
    request_basis = request.model_dump(mode="json", exclude={"max_pages", "replay_document_id"})
    saved_basis = {key: saved.get(key) for key in request_basis}
    if saved_basis.get("series_id"):
        saved_basis["series_id"] = saved_basis["series_id"].upper()
    request_basis["series_id"] = request_basis["series_id"].upper()
    if (meta.get("source_kind") != "source_adapter" or meta.get("adapter") != "alfred" or saved_basis != request_basis
            or doc.url != f"https://fred.stlouisfed.org/series/{request_basis['series_id']}"):
        raise SourceAdapterError("VINTAGE_REPLAY_MISMATCH", "The retained series, date window, cutoff and mode must match.", 409)
    raw = meta.get("raw_response")
    if (not isinstance(raw, dict) or not isinstance(raw.get("observations"), list) or not isinstance(raw.get("series"), dict)
            or hashlib.sha256(_json_bytes(raw)).hexdigest() != meta.get("payload_sha256")):
        raise SourceAdapterError("VINTAGE_REPLAY_INTEGRITY", "The stored public vintage payload is missing or failed verification.", 409)
    return doc, raw


def ingest_fred_vintage(db: Session, request: FredVintageRequest, *, api_key: str | None, user_id: str | None = None) -> SourceAdapterResult:
    replay = request.replay_document_id is not None
    if not replay and not api_key:
        raise SourceAdapterError("PROVIDER_NOT_CONFIGURED", "FRED is not configured.", 503)
    doc, raw = _retained_fred_vintage(db, request, user_id) if replay else (None, None)
    try:
        result = FredProvider(api_key).fetch_vintage_observations(request.series_id, as_of=request.as_of,
            observation_start=request.observation_start, observation_end=request.observation_end,
            mode=request.mode, max_pages=request.max_pages, retained=raw)
    except FredRequestRejected:
        raise SourceAdapterError("FRED_VINTAGE_REJECTED", "FRED rejected this series or historical window.", 422) from None
    except FredTransportUnavailable:
        raise SourceAdapterError("FRED_VINTAGE_UNAVAILABLE", "FRED could not return the requested vintage.", 503, retryable=True) from None
    except (KeyError, TypeError, RuntimeError, ValueError):
        if replay:
            raise SourceAdapterError("VINTAGE_REPLAY_INCOMPLETE", "The retained source cannot establish the requested vintage or full page window.", 409) from None
        raise
    now = datetime.now(UTC)
    record_id = f"{request.series_id.upper()}:{request.mode}:{request.as_of}:{request.observation_start}:{request.observation_end}"
    document, created = (doc, False) if replay else _document(db, adapter="alfred", company_id=None, record_id=record_id,
        title=f"{request.series_id.upper()} ALFRED vintage {request.as_of}", kind="macro_vintage",
        raw_payload={"observations": result["raw_pages"], "series": result["metadata_responses"]},
        metadata={"vintage": {k: v for k, v in result.items() if k not in {"raw_pages", "metadata_responses"}},
            "request": request.model_dump(mode="json"), "claim_type": "Source Summary"}, observed_at=now,
        url=f"https://fred.stlouisfed.org/series/{request.series_id.upper()}")
    return SourceAdapterResult(adapter="alfred", raw_document_ids=[document.id], fetched_count=result["fetched_count"],
        created_count=int(created), duplicate_count=int(not created), observed_at=now,
        status=("unavailable" if not result["numeric_count"] and result["pages_complete"] else
                "success" if result["complete"] and not result["missing_value_count"] else "partial"), warnings=result["warnings"],
        details={"observations": result["observations"], "as_of": str(request.as_of), "mode": request.mode,
                 "series_basis": result["series_basis"], "transformation": result["transformation"],
                 "complete": result["complete"], "retrieved_at": document.raw_payload_json.get("observed_at") if replay else now.isoformat(),
                 "replayed_at": now.isoformat() if replay else None, "replay_document_id": request.replay_document_id,
                 "payload_sha256": document.raw_payload_json["payload_sha256"],
                 **{key: result[key] for key in ("observation_status", "numeric_count", "missing_value_count",
                    "latest_observation_date", "latest_vintage_start", "output_type", "pages_complete", "expected_count", "history_scope")},
                 "current_macro_values_modified": False})


def _store_candidates(db: Session, company: Company, document: RawDocument, data: dict,
                       adapter: str, payload_hash: str, *, include_existing=False) -> tuple[list[int], int]:
    method = {"sec_companyfacts": ANNUAL_PARSER_VERSION, "edgartools": "edgartools_companyfacts_v1",
              "sec_filing_period": "sec_companyfacts_filing_period_v1"}.get(adapter, f"pdf_{adapter}_adapter_v1")
    methods = (method, "edgartools_companyfacts_v1") if adapter == "sec_companyfacts" else (method,)
    existing = db.scalars(select(FinancialExtractionCandidate).where(
        FinancialExtractionCandidate.raw_document_id == document.id,
        FinancialExtractionCandidate.extraction_method.in_(methods))).all()
    existing_keys = {row.source_locator_json.get("adapter_candidate_hash"): row for row in existing}
    created_ids, duplicates = [], 0
    for item in data["candidates"]:
        # A different selected page window may supply more context for the same original cell.
        stable = {**item, "source_locator_json": {key: value for key, value in item["source_locator_json"].items()
                                                   if key not in {"as_of", "continuation", "reporting_entity_scope"}}}
        identity = hashlib.sha256(_json_bytes(stable)).hexdigest()
        if identity in existing_keys:
            prior = existing_keys[identity]
            if include_existing:
                created_ids.append(prior.id)
            additions = {key: item["source_locator_json"][key] for key in ("continuation", "reporting_entity_scope")
                         if item["source_locator_json"].get(key) and not prior.source_locator_json.get(key)}
            if additions and prior.review_status == "needs_review":
                prior.source_locator_json = {**prior.source_locator_json, **additions}
            duplicates += 1
            continue
        locator = {**item["source_locator_json"], "payload_sha256": payload_hash, "source_url": document.url,
            "adapter_candidate_hash": identity, "adapter_version": data["dependency_version"]}
        fields = {key: value for key, value in item.items() if key != "source_locator_json"}
        candidate = FinancialExtractionCandidate(company_id=company.id, raw_document_id=document.id,
            **fields, source_locator_json=locator, extraction_method=method, review_status="needs_review")
        db.add(candidate)
        db.flush()
        existing_keys[identity] = candidate
        created_ids.append(candidate.id)
    if len(created_ids) > (duplicates if include_existing else 0):
        workflow = db.scalar(select(CompanySetupWorkflow).where(CompanySetupWorkflow.company_id == company.id))
        if workflow is not None:
            workflow.financial_extraction_status = "needs_review"
            workflow.current_step = "financial_review"
    return created_ids, duplicates


def read_filing_period(db, company, cik, selection):
    doc = db.get(RawDocument, selection.replay_document_id)
    if not doc or doc.company_id != company.id or doc.document_type != "sec_filing_facts":
        raise SourceAdapterError("SEC_FILING_REPLAY_NOT_FOUND", "The selected filing source does not belong to this company.", 404)
    saved = doc.raw_payload_json or {}
    context = saved.get("filing_context", {})
    if context.get("cik") != cik or context.get("accession") != selection.accession:
        raise SourceAdapterError("SEC_FILING_REPLAY_MISMATCH", "The retained source does not match the selected issuer and accession.")
    original = db.get(RawDocument, context["filing_document_id"])
    complete = db.get(RawDocument, saved["full_companyfacts_document_id"])
    if (not original or original.company_id != company.id or original.document_type != "sec_filing_original"
            or not complete or complete.company_id != company.id):
        raise SourceAdapterError("SEC_FILING_REPLAY_INCOMPLETE", "The original filing and full CompanyFacts snapshot are required.")
    filing = validate_filing_context(original.raw_text or "", original.raw_payload_json["filing_metadata"])
    filing["filing_document_id"] = original.id
    complete_facts = complete.raw_payload_json.get("companyfacts") or {}
    excerpt = filing_facts_excerpt(complete_facts, selection.accession)
    if (context != filing or original.url != filing["filing_url"] or str(complete_facts.get("cik", "")).zfill(10) != cik
            or companyfacts_payload_sha256(complete_facts) != complete.raw_payload_json.get("payload_sha256")
            or hashlib.sha256(_json_bytes(excerpt)).hexdigest() != saved.get("payload_sha256")
            or excerpt != saved.get("companyfacts")):
        raise SourceAdapterError("SEC_FILING_REPLAY_CHANGED", "The retained filing or CompanyFacts no longer matches the selected evidence.")
    return complete, original, doc, filing, excerpt


def _extract_filing_period(db, company, cik, selection, cutoff, user_agent):
    adapter = "sec_filing_period"
    if company.currency.upper() != "USD":
        raise SourceAdapterError("SEC_FILING_CURRENCY_UNSUPPORTED", "Filing-period review currently covers USD financial facts.")
    observed = datetime.now(UTC)
    if selection.replay_document_id:
        complete, original, document, filing, excerpt = read_filing_period(db, company, cik, selection)
    else:
        metadata = fetch_period_filing(cik, selection.accession, user_agent=user_agent)
        if metadata["report_end"] != selection.end.isoformat() or date.fromisoformat(metadata["filed"]) > cutoff:
            raise SourceAdapterError("SEC_FILING_DATE_MISMATCH", "The filing is outside the cutoff or reports a different period end.")
        text = fetch_sec_filing_text(metadata["filing_url"], user_agent=user_agent)
        filing = validate_filing_context(text, metadata)
        payload = fetch_company_facts(cik, user_agent=user_agent)
        complete, _, facts_url = _payload_snapshot(db, company, payload)
        original, _ = _document(db, adapter=adapter, company_id=company.id, record_id=selection.accession,
            title=f"{company.ticker} {metadata['form']} original filing", kind="sec_filing_original",
            raw_payload={"filing_metadata":metadata,"filing_text_sha256":filing["filing_text_sha256"]},
            metadata={"filing_metadata":metadata}, observed_at=observed, text=text, url=metadata["filing_url"])
        filing["filing_document_id"] = original.id
        excerpt = filing_facts_excerpt(payload, selection.accession)
        document, _ = _document(db, adapter=adapter, company_id=company.id,
            record_id=f"CIK{cik}/{selection.accession}/{filing['filing_text_sha256']}",
            title=f"{company.ticker} {metadata['form']} CompanyFacts observations", kind="sec_filing_facts",
            raw_payload=excerpt, metadata={"companyfacts":excerpt, "filing_context":filing,
                "full_companyfacts_document_id":complete.id}, observed_at=observed, url=facts_url)
    if filing["report_end"] != selection.end.isoformat() or date.fromisoformat(filing["filed"]) > cutoff:
        raise SourceAdapterError("SEC_FILING_DATE_MISMATCH", "The filing is outside the cutoff or reports a different period end.")
    data = select_filing_candidates(excerpt, filing, selection, cutoff)
    ids, duplicates = _store_candidates(db, company, document, data, adapter,
        document.raw_payload_json["payload_sha256"], include_existing=True)
    return SourceAdapterResult(adapter=adapter, raw_document_ids=[complete.id, original.id, document.id],
        candidate_ids=ids, fetched_count=data["fetched_count"], created_count=len(ids)-duplicates,
        duplicate_count=duplicates, observed_at=observed, status="partial" if not ids or "CONFLICTING_SEC_FACT_VALUES" in data["warnings"] else "success",
        warnings=data["warnings"], details={"filing_context":filing,"selection":selection.model_dump(mode="json"),
            "as_of":cutoff.isoformat(), "replay_document_id":document.id,"source_basis":"stored" if selection.replay_document_id else "sec"})


def extract_sec_facts(db: Session, company_id: int, request: SecFactsAdapterRequest, *, user_agent: str) -> SourceAdapterResult:
    company = _company(db, company_id)
    cik = company_sec_cik(company)
    if not cik or company.market != "US":
        raise SourceAdapterError("SEC_IDENTITY_REQUIRED", "SEC extraction requires a US issuer with a verified CIK.")
    if not company.currency:
        raise SourceAdapterError("REPORTING_CURRENCY_REQUIRED", "Configure the company's reporting currency before extraction.")
    cutoff = request.as_of or date.today()
    if cutoff > date.today():
        raise SourceAdapterError("INVALID_CUTOFF", "The source cutoff cannot be future dated.")
    if request.filing_period:
        return _extract_filing_period(db, company, str(cik).zfill(10), request.filing_period, cutoff, user_agent)
    payload = fetch_company_facts(cik, user_agent=user_agent)
    data = run_extraction("sec_companyfacts", _json_bytes(payload), options={"as_of": cutoff.isoformat(),
        "currency": company.currency.upper(), "max_years": request.max_years})
    now = datetime.now(UTC)
    document, created = _document(db, adapter="sec_companyfacts", company_id=company_id, record_id=f"CIK{int(cik):010d}",
        title=f"{company.ticker} SEC company facts", kind="xbrl_facts", raw_payload=payload,
        metadata={"companyfacts": payload, "dependency_version": data["dependency_version"]}, observed_at=now,
        url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json")
    ids, duplicates = _store_candidates(db, company, document, data, "sec_companyfacts", document.raw_payload_json["payload_sha256"])
    return SourceAdapterResult(adapter="sec_companyfacts", raw_document_ids=[document.id], candidate_ids=ids,
        fetched_count=data["fetched_count"], created_count=len(ids), duplicate_count=duplicates, observed_at=now,
        warnings=data["warnings"], details={"source_created": created, "excluded_count": data["excluded_count"],
            "fiscal_years": data["fiscal_years"], "missing_core_metrics_by_year": data["missing_core_metrics_by_year"],
            "dependency_version": data["dependency_version"], "as_of": cutoff.isoformat()})


def extract_stored_pdf(db: Session, company_id: int, document_id: int, request: DocumentExtractionRequest,
                       *, model_dir: str | None, python_executable: str | None = None) -> SourceAdapterResult:
    company = _company(db, company_id)
    document = db.get(RawDocument, document_id)
    if document is None or document.company_id != company_id:
        raise SourceAdapterError("SOURCE_NOT_FOUND", "Company source document not found.", 404)
    asset = db.scalar(select(DocumentAsset).where(DocumentAsset.raw_document_id == document_id))
    if asset is None or asset.mime_type != "application/pdf":
        raise SourceAdapterError("PDF_ASSET_REQUIRED", "The original stored PDF asset is required.")
    digest = hashlib.sha256(asset.content).hexdigest()
    if digest != asset.sha256 or len(asset.content) != asset.size_bytes:
        raise SourceAdapterError("SOURCE_INTEGRITY_FAILED", "Original source bytes do not match the stored evidence hash.", 409)
    period_type = "annual" if document.document_type in {"annual_report", "10-K", "10-K/A"} else (
        "quarterly" if document.document_type in {"quarterly_result", "10-Q", "10-Q/A"} else "unknown")
    data = run_extraction(request.adapter, asset.content, pages=request.pages, model_dir=model_dir,
        options={"period_type": period_type}, python_executable=python_executable if request.adapter in {"docling", "marker"} else None)
    ids, duplicates = _store_candidates(db, company, document, data, request.adapter, digest)
    return SourceAdapterResult(adapter=request.adapter, raw_document_ids=[document_id], candidate_ids=ids,
        fetched_count=data["table_count"], created_count=len(ids), duplicate_count=duplicates, observed_at=datetime.now(UTC),
        warnings=data["warnings"], details={"scanned_pages": data["scanned_pages"], "page_count": data["page_count"],
            "dependency_version": data["dependency_version"], "continued_tables": data.get("continued_tables", []),
            "original_asset_modified": False})
