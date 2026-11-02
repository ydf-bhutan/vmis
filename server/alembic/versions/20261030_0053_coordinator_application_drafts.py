"""Persist private coordinator drafts independently of submitted applications."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261030_0053"
down_revision = "20261030_0052"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "coordinator_application_drafts",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "applicant_user_id",
            sa.UUID(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("step", sa.String(20), server_default="details", nullable=False),
        sa.Column(
            "request_organization", sa.Boolean(), server_default="false", nullable=False
        ),
        sa.Column("data", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column(
            "organization_request_id",
            sa.UUID(),
            sa.ForeignKey("organization_registration_requests.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "organization_supporting_file_id",
            sa.UUID(),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "supporting_file_id",
            sa.UUID(),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "psea_certificate_file_id",
            sa.UUID(),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
        ),
        sa.UniqueConstraint(
            "applicant_user_id", "kind", name="uq_coordinator_draft_owner_kind"
        ),
        sa.CheckConstraint(
            "kind IN ('cluster','dzongkhag')", name="ck_coordinator_draft_kind"
        ),
        sa.CheckConstraint("version > 0", name="ck_coordinator_draft_version"),
        sa.CheckConstraint(
            "step IN ('details','scope','application','review')",
            name="ck_coordinator_draft_step",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(data) = 'object' AND octet_length(data::text) <= 65536",
            name="ck_coordinator_draft_data",
        ),
    )


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(
            sa.text("SELECT EXISTS (SELECT 1 FROM coordinator_application_drafts)")
        )
        .scalar()
    ):
        raise RuntimeError(
            "Cannot drop saved application drafts; preserve them before downgrading."
        )
    op.drop_table("coordinator_application_drafts")
