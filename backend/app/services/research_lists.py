from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.research_list import CompanyResearchList as ResearchList, CompanyResearchListMember as Member
from app.schemas.research_lists import (
    ResearchListArchive, ResearchListInput, ResearchListMemberRead, ResearchListPage, ResearchListRead, ResearchListReplace,
)


def _read(db: Session, selection) -> list[ResearchListRead]:
    # The header/version and membership come from the same database statement.
    rows = db.execute(
        select(ResearchList, Member.position, Company.id, Company.name, Company.ticker, Company.market)
        .outerjoin(Member, Member.list_id == ResearchList.id)
        .outerjoin(Company, Company.id == Member.company_id)
        .where(ResearchList.id.in_(selection))
        .order_by(ResearchList.id, Member.position)
        .execution_options(populate_existing=True)
    )
    result = {}
    for header, position, company_id, name, ticker, market in rows:
        if header.id not in result:
            result[header.id] = ResearchListRead(
                id=header.id, name=header.name, version=header.version, archived=header.archived,
                members=[], created_at=header.created_at, updated_at=header.updated_at,
            )
        if company_id is not None:
            result[header.id].members.append(ResearchListMemberRead(
                company_id=company_id, position=position, name=name, ticker=ticker, market=market,
            ))
    return list(result.values())


def get_list(db: Session, user_id: str, list_id: int) -> ResearchListRead:
    rows = _read(db, select(ResearchList.id).where(ResearchList.user_id == user_id, ResearchList.id == list_id))
    if not rows:
        raise HTTPException(404, "Research list not found.")
    return rows[0]


def list_page(db: Session, user_id: str, archived: bool, offset: int, limit: int) -> ResearchListPage:
    selection = select(ResearchList.id).where(ResearchList.user_id == user_id, ResearchList.archived == archived)
    total = db.scalar(select(func.count()).select_from(selection.subquery()))
    items = _read(db, selection.order_by(ResearchList.id).offset(offset).limit(limit))
    return ResearchListPage(items=items, total=total, offset=offset, limit=limit)


def _write_members(db: Session, list_id: int, company_ids: list[int]) -> None:
    if company_ids:
        found = set(db.scalars(select(Company.id).where(Company.id.in_(company_ids))))
        if found != set(company_ids):
            raise HTTPException(422, "One or more selected companies no longer exist.")
    db.execute(delete(Member).where(Member.list_id == list_id))
    if company_ids:
        db.execute(insert(Member), [
            {"list_id": list_id, "company_id": company_id, "position": position}
            for position, company_id in enumerate(company_ids, start=1)
        ])


def create_list(db: Session, user_id: str, payload: ResearchListInput) -> ResearchListRead:
    now = datetime.now(UTC)
    header = ResearchList(user_id=user_id, name=payload.name, name_key=payload.name.casefold(),
                          archived=False, version=1, created_at=now, updated_at=now)
    try:
        db.add(header)
        db.flush()
        _write_members(db, header.id, payload.company_ids)
        result = get_list(db, user_id, header.id)
        db.commit()
        return result
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "The name is already in use or a selected company has changed.") from exc


def change_list(db: Session, user_id: str, list_id: int, payload: ResearchListReplace | ResearchListArchive) -> ResearchListRead:
    selection = update(ResearchList).where(
        ResearchList.id == list_id, ResearchList.user_id == user_id, ResearchList.version == payload.expected_version,
    )
    values = {"updated_at": datetime.now(UTC), "version": payload.expected_version + 1}
    if isinstance(payload, ResearchListReplace):
        selection = selection.where(ResearchList.archived.is_(False))
        values.update(name=payload.name, name_key=payload.name.casefold())
    else:
        values["archived"] = payload.archived
    try:
        if db.execute(selection.values(**values)).rowcount != 1:
            current = get_list(db, user_id, list_id)
            if current.archived and isinstance(payload, ResearchListReplace):
                raise HTTPException(409, "Restore the archived list before editing it.")
            raise HTTPException(409, "The saved list changed. Reload its latest version before editing.")
        if isinstance(payload, ResearchListReplace):
            _write_members(db, list_id, payload.company_ids)
        result = get_list(db, user_id, list_id)
        db.commit()
        return result
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "The name is already in use or a selected company has changed.") from exc
