"""Add independently reviewed filing periods without changing annual history."""
from alembic import op
import sqlalchemy as sa

revision = "aa01periodv2"
down_revision = "z8z8z8z8z8z8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "reviewed_financial_period_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("financial_extraction_candidates.id"), unique=True, nullable=False),
        sa.Column("raw_document_id", sa.Integer(), sa.ForeignKey("raw_documents.id"), nullable=False),
        sa.Column("filing_document_id", sa.Integer(), sa.ForeignKey("raw_documents.id"), nullable=False),
        sa.Column("companyfacts_document_id", sa.Integer(), sa.ForeignKey("raw_documents.id"), nullable=False),
        sa.Column("reviewed_by", sa.String(255), nullable=False), sa.Column("review_scope", sa.String(265), nullable=False),
        sa.Column("scope_hash", sa.String(64), nullable=False), sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("claim_type", sa.String(30), nullable=False), sa.Column("metric_code", sa.String(80), nullable=False),
        sa.Column("value", sa.Float(), nullable=False), sa.Column("unit", sa.String(100), nullable=False),
        sa.Column("cik", sa.String(10), nullable=False), sa.Column("period_type", sa.String(20), nullable=False),
        sa.Column("fiscal_year", sa.Integer(), nullable=False), sa.Column("fiscal_quarter", sa.Integer()),
        sa.Column("start", sa.Date()), sa.Column("end", sa.Date(), nullable=False), sa.Column("duration_days", sa.Integer()),
        sa.Column("accounting_basis", sa.String(50), nullable=False), sa.Column("consolidation_scope", sa.String(64), nullable=False),
        sa.Column("currency", sa.String(3)), sa.Column("accession", sa.String(24), nullable=False),
        sa.Column("form", sa.String(20), nullable=False), sa.Column("published_on", sa.Date(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False), sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("source_locator", sa.JSON(), nullable=False),
        sa.UniqueConstraint("company_id", "scope_hash", "review_scope", "accession", name="uq_reviewed_period_filing"),
        sa.UniqueConstraint("company_id", "scope_hash", "review_scope", "revision_number", name="uq_reviewed_period_sequence"),
    )
    op.create_index("ix_reviewed_period_company_cursor", "reviewed_financial_period_revisions", ["company_id", "id"])


def downgrade():
    op.drop_table("reviewed_financial_period_revisions")
