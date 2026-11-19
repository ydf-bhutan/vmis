"""Add persistent coordinator onboarding policy overrides."""

import sqlalchemy as sa

from alembic import op

revision = "20261117_0098"
down_revision = "20261116_0097"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "onboarding_review_policy",
        sa.Column("allow_manual_coordinator_assignment", sa.Boolean(), nullable=True),
    )
    op.add_column(
        "onboarding_review_policy",
        sa.Column("allow_multiple_coordinators", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("onboarding_review_policy", "allow_multiple_coordinators")
    op.drop_column("onboarding_review_policy", "allow_manual_coordinator_assignment")
