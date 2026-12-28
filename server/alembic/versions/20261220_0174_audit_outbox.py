"""Stage audit events for the separate worker."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261220_0174"
down_revision = "20261220_0173"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "audit_outbox",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column(
            "enqueued_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_at", sa.DateTime(timezone=True)),
        sa.Column("failure_code", sa.String(40)),
    )
    op.create_index(
        "ix_audit_outbox_ready",
        "audit_outbox",
        ["available_at", "id"],
        postgresql_where=sa.text("failed_at IS NULL"),
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            LOCK TABLE audit_outbox IN ACCESS EXCLUSIVE MODE;
            IF EXISTS (SELECT 1 FROM audit_outbox) THEN
                RAISE EXCEPTION 'Preserve or drain queued audit events before downgrade';
            END IF;
        END
        $$;
        """
    )
    op.drop_table("audit_outbox")
