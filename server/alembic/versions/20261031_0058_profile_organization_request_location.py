"""Allow location only for new organization requests in profile drafts."""

from alembic import op

revision = "20261031_0058"
down_revision = "20261031_0057"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_profile_setup_draft_request_location",
        "profile_setup_drafts",
        "COALESCE(data->'organization'->>'mode', '') = 'request' OR NOT (COALESCE(data->'organization', '{}'::jsonb) ? 'requestLocation')",
    )


def downgrade() -> None:
    # Retain work: an older backend cannot read a saved requestLocation.
    from sqlalchemy import text

    if op.get_bind().scalar(
        text(
            "SELECT EXISTS (SELECT 1 FROM profile_setup_drafts WHERE (data->'organization') ? 'requestLocation')"
        )
    ):
        raise RuntimeError(
            "Cannot remove saved organization request locations; restore a verified backup instead"
        )
    op.drop_constraint(
        "ck_profile_setup_draft_request_location", "profile_setup_drafts", type_="check"
    )
