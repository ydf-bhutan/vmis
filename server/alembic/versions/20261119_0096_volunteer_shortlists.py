"""Private, scoped staff volunteer shortlists."""

import sqlalchemy as sa

from alembic import op

revision = "20261119_0096"
down_revision = "20261113_0095"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "volunteer_shortlists",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("purpose", sa.String(2000), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "length(btrim(name)) BETWEEN 1 AND 150", name="ck_volunteer_shortlist_name"
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE','ARCHIVED')", name="ck_volunteer_shortlist_status"
        ),
        sa.CheckConstraint("version > 0", name="ck_volunteer_shortlist_version"),
    )
    op.create_index(
        "ix_volunteer_shortlists_owner_status",
        "volunteer_shortlists",
        ["owner_user_id", "status"],
    )
    op.create_table(
        "volunteer_shortlist_members",
        sa.Column(
            "shortlist_id",
            sa.Uuid(),
            sa.ForeignKey("volunteer_shortlists.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "volunteer_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "added_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade():
    op.drop_table("volunteer_shortlist_members")
    op.drop_table("volunteer_shortlists")
