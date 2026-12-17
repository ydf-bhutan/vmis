"""Add programme-wide event settings for automatic record finalization.

A singleton row holds whether completed events are finalized automatically
and after how many days. Without a row the defaults apply (on, 14 days), so no
data is written here. Finalizing keeps the stored ``ARCHIVED`` status.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261217_0160"
down_revision = "20261217_0159"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("auto_finalize_enabled", sa.Boolean(), nullable=False),
        sa.Column("auto_finalize_after_days", sa.Integer(), nullable=False),
        sa.Column(
            "updated_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "id = 1 AND version > 0", name="ck_event_settings_singleton"
        ),
        sa.CheckConstraint(
            "auto_finalize_after_days BETWEEN 1 AND 90",
            name="ck_event_settings_finalize_days",
        ),
    )


def downgrade() -> None:
    op.drop_table("event_settings")
