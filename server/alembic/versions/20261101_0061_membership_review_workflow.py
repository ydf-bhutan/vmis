"""Membership decisions, retained history and administrator review policy."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "20261101_0061"
down_revision = "20261031_0060"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "organization_memberships",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "organization_memberships", sa.Column("review_comment_html", sa.String(12000))
    )
    op.drop_constraint("ck_org_memberships_status", "organization_memberships")
    op.create_check_constraint(
        "ck_org_memberships_status",
        "organization_memberships",
        "status IN ('PENDING','REVISION_REQUIRED','REJECTED','ACTIVE','INACTIVE','LEFT','REMOVED')",
    )
    op.create_check_constraint(
        "ck_org_membership_version", "organization_memberships", "version > 0"
    )
    op.execute(
        "UPDATE organization_memberships SET status='REJECTED' WHERE status='REMOVED' AND joined_at IS NULL"
    )
    op.drop_index("uq_org_membership_current", "organization_memberships")
    op.create_index(
        "uq_org_membership_current",
        "organization_memberships",
        ["user_id", "organization_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('PENDING','REVISION_REQUIRED','ACTIVE')"),
    )
    op.create_table(
        "organization_membership_actions",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "membership_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("organization_memberships.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("comment", sa.String(2000)),
        sa.Column("comment_html", sa.String(12000)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_membership_actions_time",
        "organization_membership_actions",
        ["membership_id", "created_at", "id"],
    )
    # Existing reviews are retained as imported decisions, without inventing a reviewer.
    op.execute(
        "INSERT INTO organization_membership_actions (id,membership_id,action,comment,created_at) SELECT gen_random_uuid(),id,'LEGACY_REVIEW',review_comment,reviewed_at FROM organization_memberships WHERE reviewed_at IS NOT NULL"
    )
    op.add_column(
        "volunteer_consents", sa.Column("review_comment_html", sa.String(12000))
    )
    op.add_column(
        "volunteer_consent_actions", sa.Column("comment_html", sa.String(12000))
    )
    op.create_table(
        "onboarding_review_policy",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("review_destination", sa.String(20), nullable=False),
        sa.Column("membership_requires_verification", sa.Boolean(), nullable=False),
        sa.Column("consent_policy", sa.String(20), nullable=False),
        sa.Column("consent_age_threshold", sa.Integer(), nullable=False),
        sa.Column(
            "updated_by_user_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("id = 1 AND version > 0", name="ck_review_policy_singleton"),
        sa.CheckConstraint(
            "review_destination IN ('COORDINATOR','ADMIN')",
            name="ck_review_policy_destination",
        ),
        sa.CheckConstraint(
            "consent_policy IN ('ALL','UNDER_AGE','NONE')",
            name="ck_review_policy_consent",
        ),
        sa.CheckConstraint(
            "consent_age_threshold BETWEEN 1 AND 100", name="ck_review_policy_age"
        ),
    )
    permissions = sa.table(
        "permissions",
        sa.column("id", pg.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("category", sa.String()),
        sa.column("module", sa.String()),
    )
    for action in ("read", "update"):
        code = f"onboarding.settings.{action}"
        op.execute(
            pg.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=f"{action.title()} onboarding settings",
                description="Configure membership and consent review policy.",
                category="Administration",
                module="onboarding",
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
        op.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='ADMIN' AND p.code=:code ON CONFLICT DO NOTHING"
            ).bindparams(code=code)
        )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; review decisions, reasons and settings must be retained."
    )
