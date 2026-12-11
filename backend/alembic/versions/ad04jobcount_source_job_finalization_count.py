"""Repair the retry counter on databases that ran the first source-job release."""

from alembic import op
import sqlalchemy as sa


revision = "ad04jobcount"
down_revision = "ac03lists"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_context().dialect.name == "postgresql":
        # Also runs in the offline SQL used for the verified installation.
        op.execute("""
            DO $migration$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_attribute
                    WHERE attrelid = 'source_jobs'::regclass
                      AND attname = 'finalization_attempts' AND NOT attisdropped
                ) THEN
                    ALTER TABLE source_jobs ADD COLUMN finalization_attempts INTEGER;
                    UPDATE source_jobs SET finalization_attempts =
                        CASE WHEN checkpoint_document_id IS NULL THEN 0 ELSE 1 END;
                    ALTER TABLE source_jobs ALTER COLUMN finalization_attempts SET NOT NULL;
                END IF;
            END
            $migration$;
        """)
        return

    columns = sa.inspect(op.get_bind()).get_columns("source_jobs")
    if not any(column["name"] == "finalization_attempts" for column in columns):
        op.add_column("source_jobs", sa.Column("finalization_attempts", sa.Integer(), server_default="0", nullable=False))
        op.execute("UPDATE source_jobs SET finalization_attempts = 1 WHERE checkpoint_document_id IS NOT NULL")


def downgrade():
    # The preceding revision already expects this counter. Keep recorded retries.
    pass
