"""Store automatic volunteer selection runs and their ordered candidate snapshots."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261129_0126"
down_revision = "20261129_0125"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "shortlist_selection_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "shortlist_id",
            sa.Uuid(),
            sa.ForeignKey("volunteer_shortlists.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("method", sa.String(8), nullable=False),
        sa.Column("algorithm", sa.String(32), nullable=False),
        sa.Column("capacity", sa.Integer()),
        sa.Column("eligible_count", sa.Integer(), nullable=False),
        sa.Column("selected_count", sa.Integer(), nullable=False),
        sa.Column("criteria", JSONB(), nullable=False),
        sa.Column("criteria_labels", JSONB(), nullable=False),
        sa.Column("pool_digest", sa.String(64), nullable=False),
        sa.Column("seed", sa.String(64)),
        sa.Column("shortlist_name", sa.String(150), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(method = 'all' AND seed IS NULL AND capacity IS NULL "
            "AND selected_count = eligible_count) OR "
            "(method = 'draw' AND seed IS NOT NULL AND capacity > 0 "
            "AND capacity IS NOT NULL AND selected_count = least(capacity, eligible_count))",
            name="ck_shortlist_selection_method",
        ),
        sa.CheckConstraint("eligible_count > 0", name="ck_shortlist_selection_pool"),
    )
    op.create_table(
        "shortlist_selection_results",
        sa.Column(
            "run_id",
            sa.Uuid(),
            sa.ForeignKey("shortlist_selection_runs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("position", sa.Integer(), primary_key=True),
        sa.Column("volunteer_user_id", sa.Uuid(), nullable=False),
        sa.UniqueConstraint(
            "run_id", "volunteer_user_id", name="uq_shortlist_selection_result"
        ),
        sa.CheckConstraint("position > 0", name="ck_shortlist_selection_position"),
    )


def downgrade() -> None:
    op.drop_table("shortlist_selection_results")
    op.drop_table("shortlist_selection_runs")
