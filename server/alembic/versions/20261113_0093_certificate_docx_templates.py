"""Store DOCX event certificate template documents."""

import sqlalchemy as sa

from alembic import op

revision = "20261113_0093_event"
down_revision = "20261113_0092_event"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_certificate_template_versions",
        sa.Column("document_template_data", sa.Text(), nullable=True),
    )
    op.add_column(
        "event_certificate_template_versions",
        sa.Column("document_template_format", sa.String(length=8), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("event_certificate_template_versions", "document_template_format")
    op.drop_column("event_certificate_template_versions", "document_template_data")
