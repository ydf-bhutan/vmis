"""Store optional applicant messages on Organization / Institution requests."""

import sqlalchemy as sa

from alembic import op

revision = "20261102_0066"
down_revision = "20261102_0065"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "organization_memberships",
        sa.Column("application_message_html", sa.String(length=12000)),
    )


def downgrade() -> None:
    op.drop_column("organization_memberships", "application_message_html")
