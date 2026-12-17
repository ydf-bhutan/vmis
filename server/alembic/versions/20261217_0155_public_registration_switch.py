"""Store whether visitors may create their own accounts."""

import sqlalchemy as sa

from alembic import op

revision = "20261217_0155"
down_revision = "20261216_0154"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # NULL keeps the configured default, so existing deployments stay open.
    op.add_column(
        "onboarding_review_policy",
        sa.Column("allow_public_registration", sa.Boolean()),
    )


def downgrade() -> None:
    op.drop_column("onboarding_review_policy", "allow_public_registration")
