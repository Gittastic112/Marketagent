"""Keep session proposals outside reported performance."""
from alembic import op
import sqlalchemy as sa

revision = "ah08close"
down_revision = "ag07earnings"
branch_labels = depends_on = None


def upgrade():
    op.create_table("close_proposals",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("portfolio_id",sa.Integer(),sa.ForeignKey("portfolios.id"),nullable=False),
        sa.Column("session_date",sa.Date(),nullable=False),
        sa.Column("fingerprint",sa.String(64),nullable=False),
        sa.Column("supersedes_id",sa.Integer(),sa.ForeignKey("close_proposals.id")),
        sa.Column("reason",sa.String(300),nullable=False),
        sa.Column("details",sa.JSON(),nullable=False),
        sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.UniqueConstraint("portfolio_id","session_date","fingerprint",name="uq_close_inputs"))
    op.create_index("ix_close_proposals_portfolio_id","close_proposals",["portfolio_id"])


def downgrade():
    op.drop_table("close_proposals")
