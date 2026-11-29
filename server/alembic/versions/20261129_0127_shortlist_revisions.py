"""Keep immutable previous shortlist selections when criteria are revised."""

import sqlalchemy as sa

from alembic import op

revision = "20261129_0127"
down_revision = "20261129_0126"
branch_labels = depends_on = None

_TABLE = "shortlist_selection_runs"
_INDEX = "ix_shortlist_selection_latest"


def upgrade() -> None:
    op.drop_constraint(
        "shortlist_selection_runs_shortlist_id_key", _TABLE, type_="unique"
    )
    op.create_index(_INDEX, _TABLE, ["shortlist_id", "applied_at", "id"])


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM shortlist_selection_runs "
            "GROUP BY shortlist_id HAVING COUNT(*) > 1)"
        )
    ):
        raise RuntimeError("Cannot downgrade while saved shortlist revisions exist")
    op.create_unique_constraint(
        "shortlist_selection_runs_shortlist_id_key", _TABLE, ["shortlist_id"]
    )
    op.drop_index(_INDEX, table_name=_TABLE)
