"""Owner-scoped durable source lookup inspection and cancellation."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.errors import PublicApiError
from app.db.session import get_db
from app.schemas.common import ApiMeta, ApiResponse
from app.schemas.source_jobs import SourceJobRead, SourceJobSubmit, SourceJobSummary, SourceWorkerStatus
from app.services.market_data import source_jobs
from app.services.market_data.source_worker_status import get_worker_status

router = APIRouter(prefix="/jobs", tags=["data-adapters"], dependencies=[Depends(get_current_user)])


def _detail(db, job):
    if job is None:
        raise PublicApiError(status_code=404, code="SOURCE_JOB_NOT_FOUND", message="Source job was not found.")
    return ApiResponse(data=source_jobs.job_detail(db, job), meta=ApiMeta(source="openfigi",
                       last_updated=job.finished_at or job.submitted_at))


@router.post("/openfigi", response_model=ApiResponse[SourceJobRead])
def submit_source_job(payload: SourceJobSubmit, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    try:
        job = source_jobs.submit_job(db, user["id"], payload)
    except source_jobs.IdempotencyConflict:
        raise PublicApiError(status_code=409, code="SOURCE_JOB_KEY_CONFLICT",
                             message="This submission key already belongs to a different lookup.") from None
    return _detail(db, job)


@router.get("", response_model=ApiResponse[list[SourceJobSummary]])
def list_source_jobs(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db),
                     user: dict = Depends(get_current_user)):
    return ApiResponse(data=[SourceJobSummary.model_validate(job)
                             for job in source_jobs.latest_jobs(db, user["id"], limit)])


@router.get("/worker-status", response_model=ApiResponse[SourceWorkerStatus])
def source_worker_status(db: Session = Depends(get_db)):
    return ApiResponse(data=get_worker_status(db))


@router.get("/{job_id}", response_model=ApiResponse[SourceJobRead])
def read_source_job(job_id: int, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return _detail(db, source_jobs.owned_job(db, user["id"], job_id))


@router.post("/{job_id}/cancel", response_model=ApiResponse[SourceJobRead])
def cancel_source_job(job_id: int, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return _detail(db, source_jobs.cancel_job(db, user["id"], job_id))
