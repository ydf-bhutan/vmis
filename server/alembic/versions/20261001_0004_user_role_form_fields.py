"""Align user and permission data with the administration forms.

Revision ID: 20261001_0004
Revises: 20260930_0003
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.db.migration_compat import columns

revision = "20261001_0004"
down_revision = "20260930_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    marital_status = postgresql.ENUM(
        "SINGLE",
        "MARRIED",
        "DIVORCED",
        "WIDOWED",
        "SEPARATED",
        "PREFER_NOT_TO_SAY",
        name="marital_status_code",
        create_type=False,
    )
    marital_status.create(op.get_bind(), checkfirst=True)

    op.alter_column("user_profiles", "first_name", nullable=True)
    op.alter_column("user_profiles", "last_name", nullable=True)
    if "marital_status" not in columns(op.get_bind(), "user_profiles"):
        op.add_column("user_profiles", sa.Column("marital_status", marital_status))
    if "qualification" not in columns(op.get_bind(), "user_profiles"):
        op.add_column("user_profiles", sa.Column("qualification", sa.String(150)))
    op.add_column("user_profiles", sa.Column("country", sa.String(100)))
    op.add_column("user_profiles", sa.Column("volunteer_term", sa.String(100)))
    op.add_column("user_profiles", sa.Column("organization", sa.String(200)))
    op.add_column("user_profiles", sa.Column("dzongkhag", sa.String(100)))
    op.add_column("user_profiles", sa.Column("gewog", sa.String(100)))
    op.add_column("user_profiles", sa.Column("village", sa.String(150)))
    op.add_column(
        "permissions",
        sa.Column("category", sa.String(100), nullable=False, server_default="Other"),
    )
    op.alter_column("permissions", "category", server_default=None)


def downgrade() -> None:
    op.drop_column("permissions", "category")
    op.drop_column("user_profiles", "village")
    op.drop_column("user_profiles", "gewog")
    op.drop_column("user_profiles", "dzongkhag")
    op.drop_column("user_profiles", "organization")
    op.drop_column("user_profiles", "volunteer_term")
    op.drop_column("user_profiles", "country")
    op.drop_column("user_profiles", "qualification")
    op.drop_column("user_profiles", "marital_status")
    op.execute("UPDATE user_profiles SET first_name = '' WHERE first_name IS NULL")
    op.execute("UPDATE user_profiles SET last_name = '' WHERE last_name IS NULL")
    op.alter_column("user_profiles", "last_name", nullable=False)
    op.alter_column("user_profiles", "first_name", nullable=False)
    postgresql.ENUM(name="marital_status_code").drop(op.get_bind(), checkfirst=True)
