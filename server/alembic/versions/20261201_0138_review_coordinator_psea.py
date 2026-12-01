"""Require reviewer approval of coordinator PSEA certificates."""

import sqlalchemy as sa

from alembic import op

revision = "20261201_0138"
down_revision = "20261201_0137"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = "coordinator_applications"
    op.add_column(table, sa.Column("psea_status", sa.String(30)))
    op.add_column(table, sa.Column("psea_review_comment", sa.String(2000)))
    op.add_column(
        table,
        sa.Column(
            "psea_version", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
    )
    op.execute(
        "UPDATE coordinator_applications SET psea_status = 'PENDING', psea_version = 1 "
        "WHERE psea_certificate_file_id IS NOT NULL"
    )
    op.create_check_constraint(
        "ck_coordinator_psea_review_state",
        table,
        "(psea_status IS NULL AND psea_certificate_file_id IS NULL AND psea_version = 0) OR "
        "(psea_status IS NOT NULL AND psea_status IN ('PENDING','APPROVED','REVISION_REQUIRED','REJECTED') "
        "AND psea_certificate_file_id IS NOT NULL AND psea_version > 0)",
    )


def downgrade() -> None:
    table = "coordinator_applications"
    op.drop_constraint("ck_coordinator_psea_review_state", table, type_="check")
    for column in ("psea_version", "psea_review_comment", "psea_status"):
        op.drop_column(table, column)
