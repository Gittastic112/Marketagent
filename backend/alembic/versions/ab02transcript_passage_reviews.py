"""Private edition-specific transcript review and opt-in local polling."""

from alembic import op
import sqlalchemy as sa

revision = "ab02transcript"
down_revision = "aa01periodv2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "transcript_passage_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("raw_documents.id"), nullable=False),
        sa.Column("anchor", sa.String(64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("classification", sa.String(32), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "user_id", "document_id", "anchor", "version", name="uq_transcript_review_version"
        ),
    )
    op.create_index("ix_transcript_passage_reviews_user_id", "transcript_passage_reviews", ["user_id"])
    op.create_table(
        "transcript_poll_schedules",
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("overlap_days", sa.Integer(), nullable=False),
        sa.Column("next_run_at", sa.DateTime(timezone=True)),
        sa.Column("last_run_id", sa.Integer(), sa.ForeignKey("processing_runs.id")),
    )
    op.create_index("ix_transcript_poll_schedules_next_run_at", "transcript_poll_schedules", ["next_run_at"])


def downgrade():
    op.drop_table("transcript_poll_schedules")
    op.drop_table("transcript_passage_reviews")
