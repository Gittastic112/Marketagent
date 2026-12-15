"""Authenticated local workspace. Clients submit judgments and source IDs only."""
from datetime import UTC, date, datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.workspace import ConfirmNote, NoteDraft, ResearchContext, SourceKey, StudyResult
from app.services import research_workspace as research
from app.services.workspace_evidence import source_detail

router = APIRouter(prefix="/workspace")


def _call(action, *args):
    try:
        return ApiResponse(data=action(*args))
    except LookupError:
        raise HTTPException(404, "This item is unavailable for the selected company, owner or date.") from None
    except research.Changed as exc:
        raise HTTPException(409, str(exc)) from None
    except PermissionError:
        raise HTTPException(403, "Private or restricted evidence cannot be exported.") from None
    except ValueError:
        raise HTTPException(422, "Check the research date or selected evidence.") from None


@router.get("/sessions", response_model=ApiResponse[dict])
def session_history(db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return _call(research.study, db, user["id"])


@router.get("/{company_id}", response_model=ApiResponse[dict])
def dated_workspace(company_id: int, on: date | None = None,
                    version: int | None = Query(None, gt=0, le=2147483647),
                    portfolio_id: int | None = Query(None, gt=0, le=2147483647),
                    db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    context = ResearchContext(on=on or datetime.now(UTC).date(), version=version, portfolio_id=portfolio_id)
    return _call(research.workspace, db, user["id"], company_id, context)


@router.get("/{company_id}/source/{key}", response_model=ApiResponse[dict])
def dated_source(company_id: int, key: SourceKey, on: date | None = None,
                 db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return _call(source_detail, db, user["id"], company_id, on or datetime.now(UTC).date(), key)


@router.post("/{company_id}/preview", response_model=ApiResponse[dict])
def preview_research(company_id: int, payload: NoteDraft, db: Session = Depends(get_db),
                     user: dict = Depends(get_current_user)):
    return _call(research.preview, db, user["id"], company_id, payload)


@router.post("/{company_id}/notes", response_model=ApiResponse[dict])
def save_research(company_id: int, payload: ConfirmNote, db: Session = Depends(get_db),
                  user: dict = Depends(get_current_user)):
    return _call(research.record, db, user["id"], company_id, payload, "note")


@router.get("/{company_id}/notes/{note_id}", response_model=ApiResponse[dict])
def saved_research(company_id: int, note_id: int, db: Session = Depends(get_db),
                   user: dict = Depends(get_current_user)):
    return _call(research.note, db, user["id"], company_id, note_id)


@router.get("/{company_id}/notes/{note_id}/csv", response_model=ApiResponse[dict])
def research_csv(company_id: int, note_id: int, db: Session = Depends(get_db),
                 user: dict = Depends(get_current_user)):
    return _call(research.export_note, db, user["id"], company_id, note_id)


@router.post("/{company_id}/sessions", response_model=ApiResponse[dict])
def record_session(company_id: int, payload: StudyResult, db: Session = Depends(get_db),
                   user: dict = Depends(get_current_user)):
    _call(research.record, db, user["id"], company_id, payload, "study")
    return _call(research.study, db, user["id"])
