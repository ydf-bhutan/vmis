"""Private, versioned drafts for incomplete profile setup."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261030_0056"
down_revision = "20261030_0055"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "profile_setup_drafts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("step", sa.String(20), nullable=False, server_default="personal"),
        sa.Column("data", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column(
            "organization_request_id",
            sa.Uuid(),
            sa.ForeignKey("organization_registration_requests.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "supporting_file_id",
            sa.Uuid(),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
        ),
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
        sa.CheckConstraint("version > 0", name="ck_profile_setup_draft_version"),
        sa.CheckConstraint(
            "step IN ('personal','organization','review')",
            name="ck_profile_setup_draft_step",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(data) = 'object' AND octet_length(data::text) <= 65536",
            name="ck_profile_setup_draft_data",
        ),
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM profile_setup_drafts)")
    ):
        raise RuntimeError(
            "Cannot discard saved profile drafts; restore a verified backup instead"
        )
    op.drop_table("profile_setup_drafts")
