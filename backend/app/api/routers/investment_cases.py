"""Private research. No handler in this router dispatches a provider or posts a trade."""
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.investment_case import Capture, CaseConfirm, CaseEdit
from app.services import case_financials, investment_cases as cases

router = APIRouter(prefix="/cases", tags=["investment cases"])


@router.get("", response_model=ApiResponse[dict])
def case_list(choices: bool = False, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=cases.catalog(db,user["id"],choices))


@router.post("", response_model=ApiResponse[dict], status_code=201)
def capture_idea(payload: Capture, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=cases.visible(db,user["id"],cases.write(db,user["id"],None,payload)))


@router.get("/{key}/price", response_model=ApiResponse[dict])
def case_price(key: UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    case=cases.read(db,user["id"],key)
    return ApiResponse(data=cases.case_forecasts.quote(db,user["id"],db.get(cases.Company,
        cases.require(case["company_id"])),cases.today()))


@router.get("/{key}/financials", response_model=ApiResponse[dict])
def case_review(key: UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=case_financials.review(db,user["id"],key))


@router.get("/{key}", response_model=ApiResponse[dict])
def get_case(key: UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=cases.visible(db,user["id"],cases.read(db,user["id"],key)))


@router.post("/{key}/preview", response_model=ApiResponse[dict])
def preview_case(key: UUID, payload: CaseEdit, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=cases.preview(db,user["id"],key,payload))


@router.post("/{key}/confirm", response_model=ApiResponse[dict])
def confirm_case(key: UUID, payload: CaseConfirm, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=cases.visible(db,user["id"],cases.write(db,user["id"],key,payload)))


@router.get("/{key}/decisions/{revision}/export", response_model=ApiResponse[dict])
def decision_record(key: UUID, revision: int, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=cases.export_decision(db,user["id"],key,revision))
