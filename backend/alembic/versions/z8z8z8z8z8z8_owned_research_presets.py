"""Pin named, owner-scoped versions of Research Lab receipts and replay requests."""
from alembic import op
import sqlalchemy as sa

revision = "z8z8z8z8z8z8"
down_revision = "y7y7y7y7y7y7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "research_preset_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("name_key", sa.String(240), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("source_run_id", sa.Integer(), sa.ForeignKey("processing_runs.id"), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("input_sha256", sa.String(64), nullable=False),
        sa.Column("output_sha256", sa.String(64), nullable=False),
        sa.Column("receipt_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "name_key", "version", name="uq_research_preset_version"),
        sa.CheckConstraint("version >= 1", name="ck_research_preset_version"),
    )
    op.create_index("ix_research_preset_owner_id", "research_preset_revisions", ["user_id", "id"])
    op.create_table(
        "research_replay_requests",
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("request_key", sa.String(36), primary_key=True),
        sa.Column("preset_id", sa.Integer(), sa.ForeignKey("research_preset_revisions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("processing_runs.id"), unique=True, nullable=False),
    )


def downgrade():
    op.drop_table("research_replay_requests")
    op.drop_index("ix_research_preset_owner_id", table_name="research_preset_revisions")
    op.drop_table("research_preset_revisions")
