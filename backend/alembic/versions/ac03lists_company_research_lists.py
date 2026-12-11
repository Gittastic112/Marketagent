"""Owner-scoped named research lists and ordered company membership."""

from alembic import op
import sqlalchemy as sa


revision = "ac03lists"
down_revision = "ab02transcript"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "company_research_lists",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version >= 1", name="ck_research_list_version"),
        sa.UniqueConstraint("user_id", "name_key", name="uq_research_list_owner_name"),
    )
    op.create_index("ix_research_list_owner_archive", "company_research_lists", ["user_id", "archived", "id"])
    op.create_table(
        "company_research_list_members",
        sa.Column("list_id", sa.Integer(), sa.ForeignKey("company_research_lists.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.CheckConstraint("position >= 1", name="ck_research_list_position"),
        sa.UniqueConstraint("list_id", "position", name="uq_research_list_position"),
    )
    op.create_index("ix_research_list_member_company", "company_research_list_members", ["company_id"])


def downgrade():
    op.drop_table("company_research_list_members")
    op.drop_table("company_research_lists")
