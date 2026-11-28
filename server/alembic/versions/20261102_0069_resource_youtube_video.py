"""Add optional YouTube videos to managed resources."""

import sqlalchemy as sa

from alembic import op

revision = "20261102_0069"
down_revision = "20261102_0068"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "resources",
        sa.Column("youtube_video_id", sa.String(length=11), nullable=True),
    )
    op.create_check_constraint(
        "ck_resources_youtube_video_id",
        "resources",
        "youtube_video_id IS NULL OR youtube_video_id ~ '^[A-Za-z0-9_-]{11}$'",
    )


def downgrade() -> None:
    op.drop_constraint("ck_resources_youtube_video_id", "resources", type_="check")
    op.drop_column("resources", "youtube_video_id")
