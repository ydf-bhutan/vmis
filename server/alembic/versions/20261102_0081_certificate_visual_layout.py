"""Store normalized visual layouts on immutable certificate versions."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261102_0081"
down_revision = "20261102_0080"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_certificate_template_versions",
        sa.Column(
            "layout_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
    )


def downgrade() -> None:
    op.drop_column("event_certificate_template_versions", "layout_json")
