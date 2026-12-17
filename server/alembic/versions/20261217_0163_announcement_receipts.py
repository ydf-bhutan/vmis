"""Require a description on announcements that readers see, and record reads.

Every announcement other than a draft must now carry a description with
visible text. Drafts stay free-form so authors can save work in progress. The
few published or scheduled rows created before this rule repeat their title as
the description, so the constraint can be validated for every existing row.

``announcement_receipts`` records when each reader first opened an
announcement. It drives unread markers, the dashboard banner and the read count
shown to announcement managers. Receipts go with their announcement or user.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261217_0163"
down_revision = "20261217_0162"
branch_labels = None
depends_on = None

HAS_DESCRIPTION = (
    "status = 'DRAFT' OR "
    "regexp_replace(content, '<[^>]*>|&nbsp;|&#160;|\\s|\\u00a0', '', 'g')"
    " <> ''"
)


def upgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE announcements SET content = '<p>' || "
            "replace(replace(replace(title, '&', '&amp;'), '<', '&lt;'), '>', '&gt;')"
            " || '</p>' WHERE NOT (" + HAS_DESCRIPTION + ")"
        )
    )
    op.create_check_constraint(
        "ck_announcements_description", "announcements", HAS_DESCRIPTION
    )
    op.create_table(
        "announcement_receipts",
        sa.Column(
            "announcement_id",
            sa.Uuid(),
            sa.ForeignKey("announcements.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "read_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_announcement_receipts_user", "announcement_receipts", ["user_id"]
    )
    op.create_index(
        "ix_announcement_receipts_announcement_read",
        "announcement_receipts",
        ["announcement_id", "read_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_announcement_receipts_announcement_read",
        table_name="announcement_receipts",
    )
    op.drop_index("ix_announcement_receipts_user", table_name="announcement_receipts")
    op.drop_table("announcement_receipts")
    op.drop_constraint("ck_announcements_description", "announcements", type_="check")
