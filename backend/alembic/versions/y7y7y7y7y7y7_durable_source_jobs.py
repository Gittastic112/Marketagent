"""Durable, owner-scoped OpenFIGI lookup jobs."""
import sqlalchemy as sa
from alembic import op

revision = "y7y7y7y7y7y7"
down_revision = "x6x6x6x6x6x6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("source_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("processing_run_id", sa.Integer(), sa.ForeignKey("processing_runs.id"), nullable=False, unique=True),
        sa.Column("request", sa.JSON(), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("finalization_attempts", sa.Integer(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("lease_token", sa.String(36)),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("checkpoint_document_id", sa.Integer(), sa.ForeignKey("raw_documents.id")),
        sa.Column("checkpoint_observed_at", sa.DateTime(timezone=True)),
        sa.Column("checkpoint_raw_hash", sa.String(64)),
        sa.Column("last_error_code", sa.String(80)),
        sa.UniqueConstraint("user_id", "idempotency_key", name="uq_source_jobs_owner_key"))
    op.create_index("ix_source_jobs_ready", "source_jobs", ["status", "next_attempt_at", "lease_expires_at"])
    op.create_table("source_worker_heartbeats",
        sa.Column("worker_role", sa.String(40), primary_key=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False))


def downgrade():
    op.drop_table("source_worker_heartbeats")
    op.drop_table("source_jobs")
