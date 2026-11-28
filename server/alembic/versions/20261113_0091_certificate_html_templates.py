"""Store self-hosted HTML/CSS certificate template documents."""

import sqlalchemy as sa

from alembic import op

revision = "20261113_0091_event"
down_revision = "20261112_0090_event"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_certificate_template_versions",
        sa.Column("html_template", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("event_certificate_template_versions", "html_template")
