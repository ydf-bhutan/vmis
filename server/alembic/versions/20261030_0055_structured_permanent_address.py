"""Name the existing structured profile geography as the permanent address.

Rename in place to preserve every selected location and legacy address note.
Public API and Python attribute names remain compatible with existing consumers.
"""

from alembic import op

revision = "20261030_0055"
down_revision = "20261030_0054"
branch_labels = depends_on = None


def upgrade() -> None:
    for old, new in (
        ("country_id", "permanent_country_id"),
        ("location_id", "permanent_location_id"),
        ("address_text", "permanent_address_details"),
    ):
        op.alter_column("user_profiles", old, new_column_name=new)
    # PostgreSQL preserves the foreign keys (including the country/location pair)
    # and their targets during column renames. Match ORM-generated index names.
    for column in ("country_id", "location_id"):
        op.execute(
            f"ALTER INDEX ix_user_profiles_{column} "
            f"RENAME TO ix_user_profiles_permanent_{column}"
        )


def downgrade() -> None:
    for column in ("country_id", "location_id"):
        op.execute(
            f"ALTER INDEX ix_user_profiles_permanent_{column} "
            f"RENAME TO ix_user_profiles_{column}"
        )
    for old, new in (
        ("permanent_country_id", "country_id"),
        ("permanent_location_id", "location_id"),
        ("permanent_address_details", "address_text"),
    ):
        op.alter_column("user_profiles", old, new_column_name=new)
