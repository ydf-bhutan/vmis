"""Store coordinator service contributions and review history."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261122_0115"
down_revision = "20261121_0114"
branch_labels = depends_on = None


def timestamps():
    return (
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def upgrade():
    op.create_table(
        "coordinator_service_contributions",
        *timestamps(),
        sa.Column(
            "event_id",
            sa.Uuid(),
            sa.ForeignKey("events.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="ASSIGNED"),
        sa.Column(
            "intervals", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("description", sa.String(2000)),
        sa.Column("feedback", sa.String(2000)),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.UniqueConstraint(
            "event_id", "user_id", name="uq_coordinator_service_event_user"
        ),
        sa.CheckConstraint(
            "status IN ('ASSIGNED','PENDING','VERIFIED','REJECTED','CHANGES_REQUESTED')",
            name="ck_coordinator_service_status",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(intervals) = 'array' AND (status = 'ASSIGNED' OR jsonb_array_length(intervals) BETWEEN 1 AND 20)",
            name="ck_coordinator_service_intervals",
        ),
        sa.CheckConstraint("version > 0", name="ck_coordinator_service_version"),
    )
    op.create_index(
        "ix_coordinator_service_user_status",
        "coordinator_service_contributions",
        ["user_id", "status"],
    )
    op.create_table(
        "coordinator_service_actions",
        *timestamps(),
        sa.Column(
            "contribution_id",
            sa.Uuid(),
            sa.ForeignKey("coordinator_service_contributions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("snapshot", JSONB(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.UniqueConstraint(
            "contribution_id", "version", name="uq_coordinator_service_action_version"
        ),
    )


def downgrade():
    op.drop_table("coordinator_service_actions")
    op.drop_table("coordinator_service_contributions")
