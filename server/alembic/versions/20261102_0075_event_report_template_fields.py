"""Add Y-VIA template fields to event reports."""

import sqlalchemy as sa

from alembic import op

revision = "20261102_0075"
down_revision = "20261102_0074"
branch_labels = depends_on = None


TEXT_FIELDS = (
    "activity_partners",
    "activity_key_outcomes",
    "initiative_name",
    "initiative_objective",
    "initiative_outcome",
    "initiative_value_addition",
    "initiative_status",
    "initiative_ydf_alignment",
    "challenges_risks",
    "opportunities",
    "upcoming_plans",
    "testimonials",
    "media_links",
)


def upgrade() -> None:
    for field in TEXT_FIELDS:
        op.add_column(
            "event_reports",
            sa.Column(
                field,
                sa.String(length=20) if field == "initiative_status" else sa.Text(),
                server_default="",
                nullable=False,
            ),
        )
    for field in ("funds_raised", "funds_received", "expenditure"):
        op.add_column(
            "event_reports",
            sa.Column(
                field,
                sa.Numeric(precision=14, scale=2),
                server_default="0",
                nullable=False,
            ),
        )
    op.create_check_constraint(
        "ck_event_reports_budget_nonnegative",
        "event_reports",
        "funds_raised >= 0 AND funds_received >= 0 AND expenditure >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_event_reports_budget_nonnegative", "event_reports", type_="check"
    )
    for field in (
        "expenditure",
        "funds_received",
        "funds_raised",
        *reversed(TEXT_FIELDS),
    ):
        op.drop_column("event_reports", field)
