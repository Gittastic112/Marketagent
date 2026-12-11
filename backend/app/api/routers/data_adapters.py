"""Explicit, authenticated official-source adapter actions; no implicit fetch on reads."""
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.errors import PublicApiError
from app.api.routers.source_jobs import router as source_job_router
from app.db.session import get_db
from app.providers.identity.history import resolve_identity_history
from app.providers.market_data.reviewed_events import market_evidence
from app.schemas.market_evidence import MarketEvidenceRead
from app.schemas.identity_history import IdentityHistoryResult
from app.schemas.common import ApiMeta, ApiResponse
from app.schemas.data_adapters import (AdapterActionRequest, AdapterActionsResult, AdapterDatedQuoteRequest,
    AdapterDatedQuoteResult, AdapterHistoryRequest, AdapterHistoryResult, CalendarScheduleRequest,
    CalendarScheduleResult, DataAdapterReceipt, IdentityMappingRequest, IdentityMappingResult,
    MarketDataRequest, MarketQuoteResult, SecurityReferenceResult)
from app.services.market_data.adapter_workflow import execute_data_adapter
from app.services.market_data.base import MarketDataProviderError

router = APIRouter(prefix="/api/data-adapters", tags=["data-adapters"], dependencies=[Depends(get_current_user)])
router.include_router(source_job_router)
OfficialProvider = Literal["fmp", "massive", "nse_mcp"]


@router.get("/market-evidence", response_model=ApiResponse[MarketEvidenceRead])
def reviewed_market_evidence(mic: str = Query(pattern=r"^[A-Za-z0-9]{4}$"),
                            ticker: str = Query(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._&/-]+$"),
                            *, start_date: date, end_date: date, known_on: date):
    if end_date < start_date:
        raise HTTPException(422, "The end date must be on or after the start date.")
    result = market_evidence(mic, ticker, start_date, end_date, known_on)
    return ApiResponse(data=result, meta=ApiMeta(status="success" if result.coverage == "reviewed_events" else "empty",
                                                source="reviewed_market_notices"))


async def _execute(db, user, provider, operation, payload):
    try:
        receipt = await execute_data_adapter(db, user_id=user["id"], provider=provider, operation=operation, request=payload)
    except MarketDataProviderError as exc:
        raise PublicApiError(status_code=exc.status_code, code=exc.code, message=exc.message,
            retryable=exc.retryable, provider=exc.provider, processing_run_id=exc.processing_run_id) from None
    coverage = getattr(receipt.result, "coverage", None)
    status = "partial" if coverage == "partial" else "empty" if coverage == "empty" else "success"
    source_time = getattr(receipt.result, "source_timestamp", None)
    stale = bool(source_time and receipt.observed_at - source_time > timedelta(minutes=20))
    warnings = list(receipt.warnings)
    if stale:
        warnings.append("Quote timestamp exceeds the 20-minute inspection freshness threshold; the market may be closed.")
    return ApiResponse(data=receipt, meta=ApiMeta(status=status, source=provider,
        last_updated=source_time or receipt.observed_at, is_stale=stale,
        warnings=warnings, confidence="medium"))


@router.post("/{provider}/quote", response_model=ApiResponse[DataAdapterReceipt[MarketQuoteResult]])
async def adapter_quote(provider: OfficialProvider, payload: MarketDataRequest,
    db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return await _execute(db, user, provider, "quote", payload)


@router.post("/{provider}/history", response_model=ApiResponse[DataAdapterReceipt[AdapterHistoryResult]])
async def adapter_history(provider: OfficialProvider, payload: AdapterHistoryRequest,
    db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return await _execute(db, user, provider, "history", payload)


@router.post("/{provider}/dated-quote", response_model=ApiResponse[DataAdapterReceipt[AdapterDatedQuoteResult]])
async def adapter_dated_quote(provider: OfficialProvider, payload: AdapterDatedQuoteRequest,
    db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return await _execute(db, user, provider, "dated_quote", payload)


@router.post("/{provider}/corporate-actions", response_model=ApiResponse[DataAdapterReceipt[AdapterActionsResult]])
async def adapter_actions(provider: OfficialProvider, payload: AdapterActionRequest,
    db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return await _execute(db, user, provider, "corporate_actions", payload)


@router.post("/{provider}/reference", response_model=ApiResponse[DataAdapterReceipt[SecurityReferenceResult]])
async def adapter_reference(provider: OfficialProvider, payload: MarketDataRequest,
    db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return await _execute(db, user, provider, "reference", payload)


@router.post("/identity/openfigi", response_model=ApiResponse[DataAdapterReceipt[IdentityMappingResult]])
async def adapter_identity(payload: IdentityMappingRequest, db: Session = Depends(get_db),
    user: dict = Depends(get_current_user)):
    return await _execute(db, user, "openfigi", "identity", payload)


@router.get("/identity/history", response_model=ApiResponse[IdentityHistoryResult])
def reviewed_identity_history(
    effective_on: date,
    known_on: date,
    identifier: str = Query(min_length=1, max_length=100, pattern=r"\S"),
    identifier_type: Literal["ticker", "issuer_id", "security_id", "listing_id"] = "ticker",
    mic: str | None = Query(default=None, pattern=r"^[a-zA-Z0-9]{4}$"),
):
    result = resolve_identity_history(
        identifier=identifier.strip(), identifier_type=identifier_type,
        effective_on=effective_on, known_on=known_on, mic=mic.upper() if mic else None,
    )
    status = {"unresolved": "empty", "ambiguous": "partial"}.get(result.resolution, "success")
    return ApiResponse(data=result, meta=ApiMeta(status=status, source="reviewed_security_history"))


@router.post("/calendars/schedule", response_model=ApiResponse[DataAdapterReceipt[CalendarScheduleResult]])
async def adapter_calendar(payload: CalendarScheduleRequest, db: Session = Depends(get_db),
    user: dict = Depends(get_current_user)):
    return await _execute(db, user, "exchange_calendar", "calendar", payload)
