"""Explicit opt-in public resource visibility; existing resources stay private."""

import sqlalchemy as sa

from alembic import op

revision = "20261102_0083"
down_revision = "20261102_0082"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "resources",
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_check_constraint(
        "ck_resources_public_access", "resources", "NOT is_public OR access_all"
    )
    op.create_index(
        "ix_resources_public_created",
        "resources",
        ["created_at", "id"],
        postgresql_where=sa.text("is_public AND status = 'ACTIVE'"),
    )


def downgrade() -> None:
    op.drop_index("ix_resources_public_created", table_name="resources")
    op.drop_constraint("ck_resources_public_access", "resources", type_="check")
    op.drop_column("resources", "is_public")
