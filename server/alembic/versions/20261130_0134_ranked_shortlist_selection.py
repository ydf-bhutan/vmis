"""Allow evidence-ranked volunteer selection runs."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261130_0134"
down_revision = "20261130_0133"
branch_labels = None
depends_on = None

TABLE = "shortlist_selection_runs"
CONSTRAINT = "ck_shortlist_selection_method"
LIMITED = (
    "capacity IS NOT NULL AND capacity > 0 "
    "AND selected_count = least(capacity, eligible_count)"
)
LEGACY = (
    "(method = 'all' AND seed IS NULL AND capacity IS NULL "
    "AND selected_count = eligible_count) OR "
    f"(method = 'draw' AND seed IS NOT NULL AND {LIMITED})"
)


def upgrade():
    op.add_column(
        TABLE,
        sa.Column("ranking", postgresql.JSONB(), server_default="[]", nullable=False),
    )
    op.add_column(
        TABLE,
        sa.Column(
            "preferences", postgresql.JSONB(), server_default="{}", nullable=False
        ),
    )
    op.add_column(TABLE, sa.Column("resolution_digest", sa.String(64), nullable=True))
    op.add_column(
        "shortlist_selection_results",
        sa.Column("evidence", postgresql.JSONB(), server_default="{}", nullable=False),
    )
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.create_check_constraint(
        CONSTRAINT,
        TABLE,
        f"{LEGACY} OR (method = 'ranked' AND seed IS NULL AND {LIMITED})",
    )


def downgrade():
    if op.get_bind().scalar(
        sa.text(f"SELECT EXISTS (SELECT 1 FROM {TABLE} WHERE method = 'ranked')")
    ):
        raise RuntimeError("Cannot downgrade while saved ranked shortlist runs exist.")
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.create_check_constraint(CONSTRAINT, TABLE, LEGACY)
    op.drop_column(TABLE, "ranking")
    op.drop_column(TABLE, "preferences")
    op.drop_column(TABLE, "resolution_digest")
    op.drop_column("shortlist_selection_results", "evidence")
