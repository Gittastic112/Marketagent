"""Authenticated explicit source actions; reading capabilities never fetches data."""
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.providers.extraction.jobs import ANNUAL_PARSER_VERSION, PACKAGES, dependency_version, extraction_dependency_conflict
from app.providers.research_sources.errors import SourceAdapterError
from app.schemas.common import ApiErrorDetail, ApiMeta, ApiResponse
from app.schemas.transcript_research import (TranscriptPoll, TranscriptResearchRead, TranscriptReviewInput,
    TranscriptReviewRead, TranscriptScheduleInput, TranscriptScheduleRead)
from app.services import transcript_research
from app.schemas.source_adapters import (DocumentExtractionRequest, FredVintageRequest, IndiaFilingsRequest,
    SecFactsAdapterRequest, SourceAdapterCapability, SourceAdapterResult, TranscriptRequest)
from app.services.source_adapters.workflows import (audited_action, extract_sec_facts, extract_stored_pdf,
    ingest_fred_vintage, ingest_transcript, intake_india_filings)

router = APIRouter(tags=["source_adapters"], dependencies=[Depends(get_current_user)])


def _run(db, user, adapter, company_id, action, *, request_context=None):
    try:
        result = audited_action(db, adapter=adapter, company_id=company_id, user_id=user["id"], action=action,
            request_context=request_context)
        return ApiResponse(data=result, meta=ApiMeta(source=adapter, status=result.status,
            last_updated=result.observed_at, warnings=result.warnings, confidence="medium"))
    except SourceAdapterError as error:
        envelope = ApiResponse(data=None, meta=ApiMeta(source=adapter, status="unavailable"),
            errors=[ApiErrorDetail(code=error.code, message=str(error), retryable=error.retryable,
                provider=adapter, processing_run_id=getattr(error, "processing_run_id", None))])
        return JSONResponse(status_code=error.status_code, content=envelope.model_dump(mode="json"))


@router.get("/api/source-adapters", response_model=ApiResponse[list[SourceAdapterCapability]])
def source_capabilities():
    settings = get_settings()
    result = []
    for adapter in PACKAGES:
        worker_python = getattr(settings, "source_adapter_python", None) if adapter in {"docling", "marker"} else None
        version = dependency_version(adapter, worker_python)
        conflict = extraction_dependency_conflict(adapter, worker_python) if version else None
        model_dir = getattr(settings, "source_adapter_model_dir", None)
        models = adapter not in {"docling", "marker"} or bool(model_dir and Path(model_dir).is_dir())
        warnings = ["Runtime compatibility and source extraction are established by individual runs."]
        if adapter == "marker":
            warnings.append("Marker 2.2.0 is excluded from the approved OCR profile because its published dependency stack conflicts with the safe Pillow/filelock versions.")
        if conflict:
            warnings.append(conflict)
        result.append(SourceAdapterCapability(adapter=adapter, available=bool(version and models and not conflict),
            dependency_version=version, status="dependency_conflict" if conflict else "ready_to_attempt" if version and models else "dependency_missing" if not version else "models_missing",
            warnings=warnings))
    for adapter, configured in (("earningscall", bool(getattr(settings, "earningscall_api_key", None))),
        ("fmp", bool(settings.fmp_api_key)), ("alfred", bool(settings.fred_api_key))):
        result.append(SourceAdapterCapability(adapter=adapter, available=configured,
            status="configured_not_live_verified" if configured else "not_configured"))
    result.extend(SourceAdapterCapability(adapter=name, available=True, status="offline_metadata_intake")
                  for name in ("india_nse", "india_bse"))
    result.append(SourceAdapterCapability(adapter="sec_issuer_transcript", available=True, status="qualified_issuer_archive",
        warnings=["Selected issuer-authored Bally prepared remarks and SEC amendments, 2006 and 2007."]))
    result.append(SourceAdapterCapability(adapter="sec_companyfacts", available=True, status="ready_to_attempt",
        dependency_version=ANNUAL_PARSER_VERSION, warnings=["Annual US-GAAP facts require review against the original filing."]))
    result.append(SourceAdapterCapability(adapter="sec_filing_period", available=True, status="ready_to_attempt",
        warnings=["Selected USD periods require an eligible SEC accession, the original inline filing and matching CompanyFacts observations."]))
    return ApiResponse(data=result)


@router.post("/api/companies/{company_id}/source-adapters/sec-facts", response_model=ApiResponse[SourceAdapterResult])
def sec_facts(company_id: int, payload: SecFactsAdapterRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    payload = payload.model_copy(update={"as_of": payload.as_of or date.today()})
    return _run(db, user, "sec_filing_period" if payload.filing_period else "sec_companyfacts", company_id,
        lambda: extract_sec_facts(db, company_id, payload, user_agent=get_settings().sec_user_agent),
        request_context=payload.model_dump(mode="json"))


@router.post("/api/companies/{company_id}/source-adapters/india-filings", response_model=ApiResponse[SourceAdapterResult])
def india_filings(company_id: int, payload: IndiaFilingsRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return _run(db, user, f"india_{payload.exchange.lower()}", company_id, lambda: intake_india_filings(db, company_id, payload),
        request_context={"exchange": payload.exchange, "record_count": len(payload.records)})


@router.post("/api/companies/{company_id}/source-adapters/transcript", response_model=ApiResponse[SourceAdapterResult])
def transcript(company_id: int, payload: TranscriptRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    settings = get_settings()
    key = getattr(settings, "earningscall_api_key", None) if payload.provider == "earningscall" else settings.fmp_api_key
    return _run(db, user, payload.provider, company_id, lambda: ingest_transcript(db, company_id, payload, api_key=key),
        request_context=payload.model_dump(mode="json"))


@router.post("/api/source-adapters/fred-vintage", response_model=ApiResponse[SourceAdapterResult])
def fred_vintage(payload: FredVintageRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return _run(db, user, "alfred", None, lambda: ingest_fred_vintage(db, payload, user_id=user["id"],
        api_key=None if payload.replay_document_id is not None else get_settings().fred_api_key),
        request_context=payload.model_dump(mode="json", exclude_none=True))


@router.post("/api/companies/{company_id}/source-adapters/documents/{document_id}/extract", response_model=ApiResponse[SourceAdapterResult])
def document_extract(company_id: int, document_id: int, payload: DocumentExtractionRequest,
                     db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return _run(db, user, payload.adapter, company_id,
        lambda: extract_stored_pdf(db, company_id, document_id, payload, model_dir=getattr(get_settings(), "source_adapter_model_dir", None),
            python_executable=getattr(get_settings(), "source_adapter_python", None)),
        request_context={"document_id": document_id, **payload.model_dump(mode="json")})


def _transcript_read(action):
    try:
        return ApiResponse(data=action(), meta=ApiMeta(source=transcript_research.ADAPTER))
    except SourceAdapterError as error:
        envelope = ApiResponse(
            data=None,
            meta=ApiMeta(source=transcript_research.ADAPTER, status="unavailable"),
            errors=[ApiErrorDetail(code=error.code, message=str(error))],
        )
        return JSONResponse(status_code=error.status_code, content=envelope.model_dump(mode="json"))


@router.get(
    "/api/companies/{company_id}/source-adapters/transcript-research",
    response_model=ApiResponse[TranscriptResearchRead],
)
def issuer_transcript_view(
    company_id: int,
    published_before: AwareDatetime | None = None,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return _transcript_read(
        lambda: transcript_research.research(db, company_id, user["id"], published_before)
    )


@router.post(
    "/api/companies/{company_id}/source-adapters/transcript-research",
    response_model=ApiResponse[SourceAdapterResult],
)
def issuer_transcript_poll(
    company_id: int,
    payload: TranscriptPoll,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return _run(
        db,
        user,
        transcript_research.ADAPTER,
        company_id,
        lambda: transcript_research.poll(db, company_id, payload, user_agent=get_settings().sec_user_agent),
        request_context=payload.model_dump(mode="json"),
    )


@router.post(
    "/api/companies/{company_id}/source-adapters/transcript-research/reviews",
    response_model=ApiResponse[TranscriptReviewRead],
)
def issuer_transcript_review(
    company_id: int,
    payload: TranscriptReviewInput,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return _transcript_read(lambda: transcript_research.review(db, company_id, user["id"], payload))


@router.put(
    "/api/companies/{company_id}/source-adapters/transcript-research/schedule",
    response_model=ApiResponse[TranscriptScheduleRead],
)
def issuer_transcript_schedule(
    company_id: int,
    payload: TranscriptScheduleInput,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return _transcript_read(lambda: transcript_research.set_schedule(db, company_id, user["id"], payload))
