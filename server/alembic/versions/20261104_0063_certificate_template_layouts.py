"""Add flexible, versioned certificate layout settings."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261104_0063"
down_revision = "20261103_0062"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_certificate_template_versions",
        sa.Column(
            "orientation", sa.String(12), server_default="LANDSCAPE", nullable=False
        ),
    )
    op.add_column(
        "event_certificate_template_versions",
        sa.Column("organization_name", sa.String(160)),
    )
    op.add_column(
        "event_certificate_template_versions",
        sa.Column("organization_logo_data", sa.Text()),
    )
    op.add_column(
        "event_certificate_template_versions", sa.Column("background_svg", sa.Text())
    )
    op.add_column(
        "event_certificate_template_versions",
        sa.Column("text_color", sa.String(7), server_default="#29231F", nullable=False),
    )
    op.add_column(
        "event_certificate_template_versions",
        sa.Column("font_family", sa.String(30), server_default="SERIF", nullable=False),
    )
    op.add_column(
        "event_certificate_template_versions",
        sa.Column(
            "signature_blocks",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    for name in ("show_event_type", "show_event_date", "show_certificate_number"):
        op.add_column(
            "event_certificate_template_versions",
            sa.Column(name, sa.Boolean(), server_default=sa.true(), nullable=False),
        )


def downgrade() -> None:
    for name in ("show_certificate_number", "show_event_date", "show_event_type"):
        op.drop_column("event_certificate_template_versions", name)
    for name in (
        "signature_blocks",
        "font_family",
        "text_color",
        "background_svg",
        "organization_logo_data",
        "organization_name",
        "orientation",
    ):
        op.drop_column("event_certificate_template_versions", name)
