"""Separate private relevance from financial review."""
from alembic import op
import sqlalchemy as sa

revision="ai09relevance"
down_revision="ah08close"
branch_labels=depends_on=None


def upgrade():
    op.create_table("relevance_records",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("user_id",sa.String(),sa.ForeignKey("users.id"),nullable=False),
        sa.Column("kind",sa.String(20),nullable=False),
        sa.Column("event_id",sa.Integer()),
        sa.Column("action",sa.String(32),nullable=False),
        sa.Column("dedupe",sa.String(64)),
        sa.Column("details",sa.JSON(),nullable=False),
        sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),
        sa.UniqueConstraint("user_id","dedupe",name="uq_rank_exposure"))
    for field in ("user_id","event_id"):
        op.create_index("ix_relevance_records_"+field,"relevance_records",[field])


def downgrade():
    op.drop_table("relevance_records")
