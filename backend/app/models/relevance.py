"""Local decisions and frozen candidate sets. Never update a financial review."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RelevanceRecord(Base):
    __tablename__="relevance_records"
    __table_args__=(UniqueConstraint("user_id","dedupe",name="uq_rank_exposure"),)

    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[str]=mapped_column(ForeignKey("users.id"),index=True)
    kind: Mapped[str]=mapped_column(String(20))
    event_id: Mapped[int|None]=mapped_column(index=True)
    action: Mapped[str]=mapped_column(String(32))
    dedupe: Mapped[str|None]=mapped_column(String(64))
    details: Mapped[dict]=mapped_column(JSON)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True))
