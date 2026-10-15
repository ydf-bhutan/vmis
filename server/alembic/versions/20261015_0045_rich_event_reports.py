"""Allow sanitized rich text in event reports."""

from alembic import op

revision = "20261015_0045"
down_revision = "20261014_0044"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_event_reports_summary", "event_reports", type_="check")
    op.drop_constraint("ck_event_reports_results", "event_reports", type_="check")
    op.create_check_constraint(
        "ck_event_reports_summary",
        "event_reports",
        "length(btrim(event_summary)) BETWEEN 1 AND 100000",
    )
    op.create_check_constraint(
        "ck_event_reports_results",
        "event_reports",
        "length(btrim(results_challenges)) BETWEEN 1 AND 100000",
    )


def downgrade() -> None:
    op.drop_constraint("ck_event_reports_summary", "event_reports", type_="check")
    op.drop_constraint("ck_event_reports_results", "event_reports", type_="check")
    op.create_check_constraint(
        "ck_event_reports_summary",
        "event_reports",
        "length(btrim(event_summary)) BETWEEN 1 AND 10000",
    )
    op.create_check_constraint(
        "ck_event_reports_results",
        "event_reports",
        "length(btrim(results_challenges)) BETWEEN 1 AND 10000",
    )
