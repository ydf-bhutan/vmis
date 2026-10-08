"""Badge definitions and typed milestone rule configuration."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261008_0020"
down_revision = "20261008_0019"
branch_labels = depends_on = None


def timestamps():
    return [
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
    ]


def upgrade():
    op.create_table(
        "recognition_levels",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(80), nullable=False, unique=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column(
            "badge_file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
            unique=True,
        ),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *timestamps(),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_recognition_levels_name"
        ),
        sa.CheckConstraint(
            "description IS NULL OR length(description) <= 10000",
            name="ck_recognition_levels_description",
        ),
        sa.CheckConstraint("display_order >= 0", name="ck_recognition_levels_order"),
    )
    op.create_index(
        "uq_recognition_levels_name_lower",
        "recognition_levels",
        [sa.text("lower(btrim(name))")],
        unique=True,
    )
    op.create_table(
        "recognition_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "recognition_level_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("recognition_levels.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("eligible_user_type", sa.String(20), nullable=False),
        sa.Column("measurement_type", sa.String(50), nullable=False),
        sa.Column("threshold_value", sa.Numeric(12, 2)),
        sa.Column("award_method", sa.String(20), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *timestamps(),
        sa.CheckConstraint(
            "eligible_user_type IN ('VOLUNTEER','COORDINATOR','BOTH')",
            name="ck_recognition_rules_recipient",
        ),
        sa.CheckConstraint(
            "measurement_type IN ('VERIFIED_VOLUNTEER_HOURS','COORDINATOR_SERVICE_YEARS','VERIFIED_ACHIEVEMENT')",
            name="ck_recognition_rules_measurement",
        ),
        sa.CheckConstraint(
            "award_method IN ('AUTOMATIC','MANUAL')", name="ck_recognition_rules_award"
        ),
        sa.CheckConstraint(
            "expires_at IS NULL OR expires_at > effective_at",
            name="ck_recognition_rules_dates",
        ),
        sa.CheckConstraint(
            "(measurement_type = 'VERIFIED_ACHIEVEMENT' AND threshold_value IS NULL AND award_method = 'MANUAL') OR (measurement_type <> 'VERIFIED_ACHIEVEMENT' AND threshold_value > 0 AND threshold_value IS NOT NULL)",
            name="ck_recognition_rules_threshold",
        ),
        sa.CheckConstraint(
            "(measurement_type <> 'COORDINATOR_SERVICE_YEARS' OR eligible_user_type IN ('COORDINATOR','BOTH')) AND (measurement_type <> 'VERIFIED_VOLUNTEER_HOURS' OR eligible_user_type IN ('VOLUNTEER','BOTH'))",
            name="ck_recognition_rules_compatibility",
        ),
    )
    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        *[
            sa.column(key, sa.String())
            for key in ("code", "name", "description", "category", "module")
        ],
    )
    for action, label in (
        ("read", "View"),
        ("create", "Create"),
        ("update", "Edit"),
        ("deactivate", "Activate or deactivate"),
        ("delete", "Delete"),
    ):
        code = f"badge_rules.{action}"
        op.execute(
            postgresql.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=f"{label} badge and milestone rules",
                description=f"{label} recognition rule definitions.",
                category="Categories & Frameworks",
                module="badge_rules",
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
        op.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p "
                + f"WHERE r.code='ADMIN' AND p.code='{code}' ON CONFLICT DO NOTHING"
            )
        )


def downgrade():
    codes = ",".join(
        f"'badge_rules.{action}'"
        for action in ("read", "create", "update", "deactivate", "delete")
    )
    op.execute(
        sa.text(
            f"DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code IN ({codes}))"
        )
    )
    op.execute(sa.text(f"DELETE FROM permissions WHERE code IN ({codes})"))
    op.drop_table("recognition_rules")
    op.drop_table("recognition_levels")
