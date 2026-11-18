"""Allow word-limited certificate participation text."""

import sqlalchemy as sa

from alembic import op

revision = "20261117_0096"
down_revision = "20261113_0095"
branch_labels = depends_on = None


def upgrade() -> None:
    op.alter_column(
        "event_certificate_template_versions",
        "participation_text",
        existing_type=sa.String(length=160),
        type_=sa.Text(),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "event_certificate_template_versions",
        "participation_text",
        existing_type=sa.Text(),
        type_=sa.String(length=160),
        existing_nullable=False,
    )
