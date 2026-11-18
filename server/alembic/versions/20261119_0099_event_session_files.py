"""Attach private attendance evidence to an event day."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261119_0099"
down_revision = "20261118_0098"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_session_files",
        sa.Column("event_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["event_session_id"], ["event_sessions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["file_id"], ["files.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("event_session_id", "file_id"),
    )
    op.create_index(
        "ix_event_session_files_file_id", "event_session_files", ["file_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_event_session_files_file_id", table_name="event_session_files")
    op.drop_table("event_session_files")
