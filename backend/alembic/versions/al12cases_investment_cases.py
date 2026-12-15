"""Add private case history without deriving decisions from prior research."""
from alembic import op
import sqlalchemy as sa

revision = "al12cases"
down_revision = "ak11workspace"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "case_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("case_id", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "request_id", name="uq_case_request"),
        sa.UniqueConstraint("user_id", "case_id", "revision", name="uq_case_revision"),
    )


def downgrade():
    op.drop_table("case_revisions")
