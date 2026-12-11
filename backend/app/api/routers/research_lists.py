from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.research_lists import ResearchListArchive, ResearchListInput, ResearchListPage, ResearchListRead, ResearchListReplace
from app.services import research_lists


router = APIRouter(prefix="/api/research-lists", tags=["research lists"])


@router.get("", response_model=ApiResponse[ResearchListPage])
def list_research_lists(archived: bool = False, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100),
                        db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=research_lists.list_page(db, user["id"], archived, offset, limit))


@router.post("", response_model=ApiResponse[ResearchListRead], status_code=201)
def create_research_list(payload: ResearchListInput, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=research_lists.create_list(db, user["id"], payload))


@router.get("/{list_id}", response_model=ApiResponse[ResearchListRead])
def read_research_list(list_id: int, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=research_lists.get_list(db, user["id"], list_id))


@router.put("/{list_id}", response_model=ApiResponse[ResearchListRead])
def replace_research_list(list_id: int, payload: ResearchListReplace,
                          db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=research_lists.change_list(db, user["id"], list_id, payload))


@router.patch("/{list_id}/archive", response_model=ApiResponse[ResearchListRead])
def archive_research_list(list_id: int, payload: ResearchListArchive,
                          db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return ApiResponse(data=research_lists.change_list(db, user["id"], list_id, payload))
