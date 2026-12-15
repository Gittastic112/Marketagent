from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.helpers import get_or_404
from app.api.dependencies import get_current_user
from app.schemas.common import ApiResponse
from app.schemas.evidence import SourceFactRevisionRead
from app.db.session import get_db
from app.models import Company
from app.schemas.financials import SourceFactPage
from app.services.source_fact_history import list_source_facts_as_of, source_fact_page
from app.schemas.dated_inputs import DatedInputsRead
from app.services.dated_financial_inputs import dated_financial_inputs
from app.schemas.financial_period_history import FinancialPeriodHistoryPage
from app.services.reviewed_financial_periods import period_history


router = APIRouter()


@router.get("/api/companies/{company_id}/financial-period-history", response_model=ApiResponse[FinancialPeriodHistoryPage])
def get_financial_period_history(company_id: int, public_on: date | None = None, recorded_as_of: datetime | None = None,
                                 before_id: int | None = Query(default=None, ge=1), limit: int = Query(default=50, ge=1, le=100),
                                 db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    get_or_404(db, Company, company_id)
    return ApiResponse(data=period_history(db, company_id, current_user["id"], public_on=public_on,
                                          recorded_as_of=recorded_as_of, before_id=before_id, limit=limit))


@router.get("/companies/{company_id}/dated-inputs", response_model=ApiResponse[DatedInputsRead])
def get_dated_inputs(company_id: int, valuation_date: date,
    knowledge: Literal["available_by_date", "latest_recorded"] = "available_by_date",
    track: Literal["operating", "bank_equity", "equity_cash_flow"] = "operating",
    db: Session = Depends(get_db)):
    get_or_404(db, Company, company_id)
    return ApiResponse(data=dated_financial_inputs(db, company_id, valuation_date=valuation_date,
        knowledge=knowledge, track=track))


@router.get(
    "/companies/{company_id}/source-facts",
    response_model=ApiResponse[list[SourceFactRevisionRead]],
)
def get_company_source_facts(
    company_id: int,
    as_of: datetime | None = None,
    db: Session = Depends(get_db),
) -> ApiResponse[list]:
    get_or_404(db, Company, company_id)
    return ApiResponse(data=list_source_facts_as_of(db, company_id, as_of=as_of))


@router.get("/companies/{company_id}/source-facts/history", response_model=ApiResponse[SourceFactPage])
def get_source_fact_history(
    company_id: int, as_of: AwareDatetime | None = None, before_end: date | None = None,
    before_id: int | None = Query(default=None, ge=1), limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if (before_id is None) != (before_end is None) or (before_id is not None and as_of is None):
        raise HTTPException(422, "Continue history with its recording cutoff, period end and revision ID.")
    get_or_404(db, Company, company_id)
    return ApiResponse(data=source_fact_page(db, company_id, as_of=as_of, before_end=before_end,
                                             before_id=before_id, limit=limit))
