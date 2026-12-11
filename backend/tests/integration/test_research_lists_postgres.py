from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Company, User
from app.schemas.research_lists import ResearchListInput, ResearchListReplace
from app.services.research_lists import change_list, create_list, get_list
from test_ingestion_postgres import pg_engine


def test_concurrent_reorders_cannot_mix_two_versions(pg_engine):
    owner = "mock-lists-owner"
    with Session(pg_engine) as db:
        db.add(User(id=owner, email="owner@example.invalid"))
        companies = [Company(ticker=t, name=f"Mock Data {t}") for t in ("M1", "M2", "M3")]
        db.add_all(companies)
        db.commit()
        ids = [company.id for company in companies]
        original = create_list(db, owner, ResearchListInput(name="Starting order", company_ids=ids))
    ready = Barrier(2)

    def change(order):
        with Session(pg_engine) as db:
            ready.wait(timeout=10)
            try:
                result = change_list(db, owner, original.id, ResearchListReplace(
                    name="Reordered", company_ids=order, expected_version=1))
                return 200, [row.company_id for row in result.members]
            except HTTPException as exc:
                return exc.status_code, []

    with ThreadPoolExecutor(max_workers=2) as pool:
        winners = list(pool.map(change, [ids[::-1], ids[1:] + ids[:1]]))
    assert sorted(status for status, _ in winners) == [200, 409]
    with Session(pg_engine) as db:
        row = get_list(db, owner, original.id)
        assert row.version == 2 and [m.company_id for m in row.members] == next(order for status, order in winners if status == 200)
