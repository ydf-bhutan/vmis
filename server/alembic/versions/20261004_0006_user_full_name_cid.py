"""Add full name and CID to managed user profiles.

Revision ID: 20261004_0006
<<<<<<< HEAD
Revises: 20261001_0004
=======
Revises: 20261001_0005
>>>>>>> origin/development
"""

import sqlalchemy as sa

from alembic import op

revision = "20261004_0006"
<<<<<<< HEAD
down_revision = "20261001_0004"
=======
down_revision = "20261001_0005"
>>>>>>> origin/development
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_profiles", sa.Column("full_name", sa.String(200)))
    op.add_column("user_profiles", sa.Column("cid", sa.String(11)))
    op.execute(
        """
        UPDATE user_profiles
        SET full_name = NULLIF(
            trim(concat_ws(' ', first_name, middle_name, last_name)),
            ''
        )
        """
    )
    op.create_index("uq_user_profiles_cid", "user_profiles", ["cid"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_user_profiles_cid", table_name="user_profiles")
    op.drop_column("user_profiles", "cid")
    op.drop_column("user_profiles", "full_name")
