"""Add private inbox positions and temporary deferrals. No prior decision is inferred."""
from alembic import op
import sqlalchemy as sa

revision = "ae05reviewpos"
down_revision = "ad04jobcount"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("review_activity",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.String(255), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("group_id", sa.String(64), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("prior_action", sa.String(16)),
        sa.Column("reason", sa.String(240)),
        sa.Column("scope_json", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "sequence", name="uq_review_activity_user_sequence"))
    op.create_index("ix_review_activity_user_id", "review_activity", ["user_id"])


def downgrade():
    op.drop_table("review_activity")
