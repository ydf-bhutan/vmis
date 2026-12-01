"""Store additional onboarding policy controls."""

import sqlalchemy as sa

from alembic import op

revision = "20261201_0145"
down_revision = "20261201_0144"
branch_labels = depends_on = None

TABLE = "onboarding_review_policy"
CHECK = "ck_review_policy_consent_fallback"
FLAGS = (
    "allow_independent_volunteers",
    "require_verified_email_for_applications",
    "area_can_review_organizations",
)


def upgrade() -> None:
    for name in FLAGS:
        op.add_column(TABLE, sa.Column(name, sa.Boolean()))
    op.add_column(TABLE, sa.Column("consent_fallback", sa.String(20)))
    op.create_check_constraint(
        CHECK, TABLE, "consent_fallback IN ('ADMIN','ADMIN_AND_AREA')"
    )


def downgrade() -> None:
    op.drop_constraint(CHECK, TABLE, type_="check")
    op.drop_column(TABLE, "consent_fallback")
    for name in FLAGS:
        op.drop_column(TABLE, name)
