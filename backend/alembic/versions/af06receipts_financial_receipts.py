"""Append-only evidence receipts. Existing approvals have unknown scope."""
from alembic import op
import sqlalchemy as sa

revision = "af06receipts"
down_revision = "ae05reviewpos"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("financial_receipts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("financial_extraction_candidates.id"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("supersedes_id", sa.Integer(), sa.ForeignKey("financial_receipts.id")),
        sa.Column("policy", sa.String(64), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "candidate_id", "sequence", name="uq_financial_receipt_owner"))
    for column in ("company_id", "candidate_id"):
        op.create_index(f"ix_financial_receipts_{column}", "financial_receipts", [column])


def downgrade():
    op.drop_table("financial_receipts")
