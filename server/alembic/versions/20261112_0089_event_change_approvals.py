"""Add staged approvals for changes to published events."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261112_0089_event"
down_revision = "20261112_0088_event"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_approval_requests",
        sa.Column(
            "request_type",
            sa.String(length=30),
            server_default="PUBLICATION",
            nullable=False,
        ),
    )
    op.add_column(
        "event_approval_requests",
        sa.Column(
            "proposed_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
    )
    op.create_check_constraint(
        "ck_event_approval_request_type",
        "event_approval_requests",
        "request_type IN ('PUBLICATION','CHANGE')",
    )


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM event_approval_requests WHERE request_type = 'CHANGE')"
        )
    ):
        raise RuntimeError("Cannot downgrade while event change requests exist")
    op.drop_constraint(
        "ck_event_approval_request_type", "event_approval_requests", type_="check"
    )
    op.drop_column("event_approval_requests", "proposed_data")
    op.drop_column("event_approval_requests", "request_type")
