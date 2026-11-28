"""Remove self-declared profile interests."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261119_0105"
down_revision = "20261119_0104"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_portfolio_interests", "user_portfolios", type_="check")
    op.drop_column("user_portfolios", "interests")


def downgrade() -> None:
    op.add_column(
        "user_portfolios",
        sa.Column(
            "interests",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.create_check_constraint(
        "ck_portfolio_interests",
        "user_portfolios",
        "jsonb_typeof(interests) = 'array' AND jsonb_array_length(interests) <= 50",
    )
