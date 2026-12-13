"""Add external learning platform links to resources."""

import sqlalchemy as sa

from alembic import op

revision = "20261212_0148"
down_revision = "20261212_0147"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("resources", sa.Column("learning_platform_url", sa.String(2048)))
    op.create_check_constraint(
        "ck_resources_platform_video",
        "resources",
        "learning_platform_url IS NULL OR youtube_video_id IS NULL",
    )


def downgrade() -> None:
    op.drop_constraint("ck_resources_platform_video", "resources", type_="check")
    op.drop_column("resources", "learning_platform_url")
