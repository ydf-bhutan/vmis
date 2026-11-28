"""Referential integrity for the existing own-account avatar reference."""

import sqlalchemy as sa

from alembic import op

revision = "20261008_0016"
down_revision = "20261007_0015"
branch_labels = depends_on = None


def upgrade():
    # Legacy UUID fields had no FK. Clear only dangling references before adding it.
    op.execute(
        sa.text(
            "UPDATE user_profiles p SET profile_image_file_id=NULL WHERE profile_image_file_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM files f WHERE f.id=p.profile_image_file_id)"
        )
    )
    op.create_foreign_key(
        "fk_user_profiles_avatar_file",
        "user_profiles",
        "files",
        ["profile_image_file_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_user_profiles_profile_image_file_id",
        "user_profiles",
        ["profile_image_file_id"],
    )


def downgrade():
    op.drop_index("ix_user_profiles_profile_image_file_id", table_name="user_profiles")
    op.drop_constraint(
        "fk_user_profiles_avatar_file", "user_profiles", type_="foreignkey"
    )
