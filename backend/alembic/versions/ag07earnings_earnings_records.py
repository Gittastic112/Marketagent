"""Add private monitoring records. Do not opt existing owners into any checks."""
from alembic import op
import sqlalchemy as sa

revision = "ag07earnings"
down_revision = "af06receipts"
branch_labels = depends_on = None


def upgrade():
    op.create_table("earnings_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("identity", sa.String(64), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("processing_runs.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "company_id", "kind", "identity", name="uq_earnings_identity"))
    op.create_index("ix_earnings_records_company_id", "earnings_records", ["company_id"])


def downgrade():
    op.drop_table("earnings_records")
