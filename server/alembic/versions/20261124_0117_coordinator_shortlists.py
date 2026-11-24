"""Distinguish coordinator shortlists from existing volunteer shortlists."""

import sqlalchemy as sa

from alembic import op

revision = "20261124_0117"
down_revision = "20261123_0116"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "volunteer_shortlists",
        sa.Column("kind", sa.String(20), nullable=False, server_default="volunteer"),
    )
    op.create_check_constraint(
        "ck_shortlist_kind",
        "volunteer_shortlists",
        "kind IN ('volunteer', 'coordinator')",
    )


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT 1 FROM volunteer_shortlists WHERE kind = 'coordinator' LIMIT 1"
            )
        )
        .first()
    ):
        raise RuntimeError("Downgrade would misclassify saved coordinator shortlists")
    op.drop_constraint("ck_shortlist_kind", "volunteer_shortlists", type_="check")
    op.drop_column("volunteer_shortlists", "kind")
