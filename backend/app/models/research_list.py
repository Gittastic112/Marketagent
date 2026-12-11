from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CompanyResearchList(Base):
    __tablename__ = "company_research_lists"
    __table_args__ = (
        UniqueConstraint("user_id", "name_key", name="uq_research_list_owner_name"),
        CheckConstraint("version >= 1", name="ck_research_list_version"),
        Index("ix_research_list_owner_archive", "user_id", "archived", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(255), ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(Text)
    version: Mapped[int]
    archived: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CompanyResearchListMember(Base):
    __tablename__ = "company_research_list_members"
    __table_args__ = (
        UniqueConstraint("list_id", "position", name="uq_research_list_position"),
        CheckConstraint("position >= 1", name="ck_research_list_position"),
        Index("ix_research_list_member_company", "company_id"),
    )

    list_id: Mapped[int] = mapped_column(ForeignKey("company_research_lists.id", ondelete="CASCADE"), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"), primary_key=True)
    position: Mapped[int]
