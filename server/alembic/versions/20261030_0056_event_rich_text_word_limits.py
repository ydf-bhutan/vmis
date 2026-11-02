"""Allow word-based rich text limits for events and reports."""

from alembic import op

revision = "20261030_0056"
down_revision = "20261030_0055"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_events_description", "events", type_="check")
    op.create_check_constraint(
        "ck_events_description",
        "events",
        "description IS NULL OR length(description) <= 500000",
    )
    op.drop_constraint("ck_event_reports_summary", "event_reports", type_="check")
    op.drop_constraint("ck_event_reports_results", "event_reports", type_="check")
    op.create_check_constraint(
        "ck_event_reports_summary",
        "event_reports",
        "length(btrim(event_summary)) BETWEEN 1 AND 500000",
    )
    op.create_check_constraint(
        "ck_event_reports_results",
        "event_reports",
        "length(btrim(results_challenges)) BETWEEN 1 AND 500000",
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (
                SELECT 1 FROM events
                WHERE description IS NOT NULL AND length(description) > 10000
            ) OR EXISTS (
                SELECT 1 FROM event_reports
                WHERE length(btrim(event_summary)) > 100000
                   OR length(btrim(results_challenges)) > 100000
            ) THEN
                RAISE EXCEPTION 'Event rich text exceeds the previous storage limits';
            END IF;
        END $$;
        """
    )
    op.drop_constraint("ck_events_description", "events", type_="check")
    op.create_check_constraint(
        "ck_events_description",
        "events",
        "description IS NULL OR length(description) <= 10000",
    )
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
