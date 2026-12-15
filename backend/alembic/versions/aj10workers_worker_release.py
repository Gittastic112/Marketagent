"""Historical heartbeats have no established release identity."""
from alembic import op
import sqlalchemy as sa

revision="aj10workers"
down_revision="ai09relevance"
branch_labels=depends_on=None


def upgrade():
    op.add_column("source_worker_heartbeats",sa.Column("release_id",sa.String(40),nullable=True))


def downgrade():
    op.drop_column("source_worker_heartbeats","release_id")
