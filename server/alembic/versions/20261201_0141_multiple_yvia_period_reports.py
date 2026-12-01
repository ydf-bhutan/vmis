"""Allow multiple Y-VIA reports for the same Organization / Institution period."""

from alembic import op

revision = "20261201_0141"
down_revision = "20261201_0140"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "uq_yvia_report_period", "yvia_period_reports", type_="unique"
    )
    op.create_index(
        "ix_yvia_report_period",
        "yvia_period_reports",
        ["organization_id", "date_from", "date_to"],
    )


def downgrade() -> None:
    op.execute(
        """DO $$ BEGIN
          IF EXISTS (
            SELECT 1 FROM yvia_period_reports
            GROUP BY organization_id, date_from, date_to
            HAVING count(*) > 1
          ) THEN
            RAISE EXCEPTION 'Multiple Y-VIA reports exist for a reporting period; resolve duplicates before downgrade.';
          END IF;
        END $$"""
    )
    op.drop_index("ix_yvia_report_period", table_name="yvia_period_reports")
    op.create_unique_constraint(
        "uq_yvia_report_period",
        "yvia_period_reports",
        ["organization_id", "date_from", "date_to"],
    )
