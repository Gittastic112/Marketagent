from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import ApiResponse, ProcessingRunRead
from app.db.session import get_db
from app.models import ProcessingRun
from app.api.dependencies import get_current_user
from app.services.processing_run_visibility import visible_processing_run_filter
from app.services.fred_revision_review import review_for_run


router = APIRouter()


@router.get("/processing-runs", response_model=ApiResponse[list[ProcessingRunRead]])
def list_processing_runs(run_id: int | None = Query(None, gt=0, le=2147483647),
                         db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    query = select(ProcessingRun).where(visible_processing_run_filter(current_user["id"]))
    if run_id is not None:
        query = query.where(ProcessingRun.id == run_id)
    runs = db.scalars(query.order_by(ProcessingRun.created_at.desc(), ProcessingRun.id.desc()).limit(100))
    return ApiResponse(data=[{**ProcessingRunRead.model_validate(run).model_dump(),
                              "revision_review": review_for_run(run)} for run in runs])
