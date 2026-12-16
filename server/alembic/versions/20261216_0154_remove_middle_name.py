"""Store names as a required first name and an optional last name only."""

import sqlalchemy as sa

from alembic import op

revision = "20261216_0154"
down_revision = "20261214_0153"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Keep existing middle names as the leading part of the last name.
    op.execute(
        """
        UPDATE user_profiles
        SET last_name = left(
            concat_ws(' ', trim(middle_name), NULLIF(trim(last_name), '')), 100
        )
        WHERE NULLIF(trim(middle_name), '') IS NOT NULL
        """
    )
    op.drop_column("user_profiles", "middle_name")
    # Draft schemas reject unknown keys, so saved drafts must drop the field too.
    op.execute(
        """
        UPDATE profile_setup_drafts
        SET data = data #- '{personal,middleName}'
        WHERE data->'personal' ? 'middleName'
        """
    )
    op.execute(
        """
        UPDATE coordinator_application_drafts
        SET data = data - 'middleName'
        WHERE data ? 'middleName'
        """
    )


def downgrade() -> None:
    # Merged names cannot be split again; the column returns empty.
    op.add_column("user_profiles", sa.Column("middle_name", sa.String(100)))
