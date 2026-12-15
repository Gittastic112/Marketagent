"""Keep notes and voluntary study records separate from valuation assumptions."""
from alembic import op
import sqlalchemy as sa

revision = "ak11workspace"
down_revision = "aj10workers"
branch_labels = depends_on = None


def upgrade():
    op.create_table("research_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "request_id", name="uq_research_record_request"))
    for field in ("user_id", "company_id"):
        op.create_index("ix_research_records_" + field, "research_records", [field])


def downgrade():
    op.drop_table("research_records")
