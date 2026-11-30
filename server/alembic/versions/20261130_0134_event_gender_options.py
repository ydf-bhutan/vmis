"""Add profile privacy choices to event gender eligibility."""

from alembic import op

revision = "20261130_0134"
down_revision = "20261130_0133"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_events_allowed_gender", "events", type_="check")
    op.create_check_constraint(
        "ck_events_allowed_gender",
        "events",
        "allowed_gender IN ('ALL','FEMALE','MALE','OTHER','PREFER_NOT_TO_SAY')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_events_allowed_gender", "events", type_="check")
    op.create_check_constraint(
        "ck_events_allowed_gender",
        "events",
        "allowed_gender IN ('ALL','FEMALE','MALE','OTHER')",
    )
