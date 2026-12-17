"""Let announcement managers pin an announcement for every reader.

A pinned announcement stays at the top of readers' lists and on the dashboard
until it is unpinned or its optional end time passes. Unread markers now only
cover announcements published after a reader's account was created, so pins
are how managers make sure newcomers see standing information.

``pinned_until`` only means something while ``is_pinned`` is set. The partial
index serves the reader query for live pins, which is a handful of rows.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261217_0164"
down_revision = "20261217_0163"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "announcements",
        sa.Column("is_pinned", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "announcements",
        sa.Column("pinned_until", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_announcements_pin_until",
        "announcements",
        "pinned_until IS NULL OR is_pinned",
    )
    op.create_index(
        "ix_announcements_live_pins",
        "announcements",
        ["published_at", "id"],
        postgresql_where=sa.text("is_pinned AND deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_announcements_live_pins", table_name="announcements")
    op.drop_constraint("ck_announcements_pin_until", "announcements", type_="check")
    op.drop_column("announcements", "pinned_until")
    op.drop_column("announcements", "is_pinned")
