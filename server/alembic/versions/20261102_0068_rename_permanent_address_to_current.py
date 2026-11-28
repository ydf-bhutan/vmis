"""Rename user profile permanent address fields to current address."""

from alembic import op

revision = "20261102_0068"
down_revision = "20261102_0067"
branch_labels = depends_on = None


def upgrade() -> None:
    # Rename in place: existing address values, foreign keys and composite
    # country/location constraint are preserved by PostgreSQL.
    for old, new in (
        ("permanent_country_id", "current_country_id"),
        ("permanent_location_id", "current_location_id"),
        ("permanent_address_details", "current_address_details"),
    ):
        op.alter_column("user_profiles", old, new_column_name=new)

    for old, new in (
        (
            "ix_user_profiles_permanent_country_id",
            "ix_user_profiles_current_country_id",
        ),
        (
            "ix_user_profiles_permanent_location_id",
            "ix_user_profiles_current_location_id",
        ),
    ):
        op.execute(f'ALTER INDEX "{old}" RENAME TO "{new}"')


def downgrade() -> None:
    for old, new in (
        (
            "ix_user_profiles_current_country_id",
            "ix_user_profiles_permanent_country_id",
        ),
        (
            "ix_user_profiles_current_location_id",
            "ix_user_profiles_permanent_location_id",
        ),
    ):
        op.execute(f'ALTER INDEX "{old}" RENAME TO "{new}"')

    for old, new in (
        ("current_country_id", "permanent_country_id"),
        ("current_location_id", "permanent_location_id"),
        ("current_address_details", "permanent_address_details"),
    ):
        op.alter_column("user_profiles", old, new_column_name=new)
