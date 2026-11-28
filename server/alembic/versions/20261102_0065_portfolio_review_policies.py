"""Versioned skill/achievement policies and explicit publication without review."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "20261102_0065"
down_revision = "20261102_0064"
branch_labels = depends_on = None

DESTINATIONS = "review_destination IN ('COORDINATOR','ORGANIZATION_COORDINATOR','AREA_COORDINATOR','ADMIN')"


def upgrade() -> None:
    op.create_table(
        "portfolio_review_policies",
        sa.Column("kind", sa.String(20), primary_key=True),
        sa.Column(
            "verification_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "review_destination",
            sa.String(32),
            nullable=False,
            server_default="COORDINATOR",
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_by_user_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.CheckConstraint(
            "kind IN ('SKILL','ACHIEVEMENT')", name="ck_portfolio_policy_kind"
        ),
        sa.CheckConstraint(DESTINATIONS, name="ck_portfolio_policy_destination"),
        sa.CheckConstraint("version > 0", name="ck_portfolio_policy_version"),
    )
    op.bulk_insert(
        sa.table("portfolio_review_policies", sa.column("kind", sa.String())),
        [{"kind": "SKILL"}, {"kind": "ACHIEVEMENT"}],
    )
    op.add_column(
        "portfolio_records",
        sa.Column(
            "verification_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "portfolio_records",
        sa.Column(
            "review_destination",
            sa.String(32),
            nullable=False,
            server_default="COORDINATOR",
        ),
    )
    op.add_column(
        "portfolio_records",
        sa.Column("policy_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_foreign_key(
        "fk_portfolio_records_policy_kind",
        "portfolio_records",
        "portfolio_review_policies",
        ["kind"],
        ["kind"],
        ondelete="RESTRICT",
    )
    op.drop_constraint("ck_portfolio_record_status", "portfolio_records", type_="check")
    op.create_check_constraint(
        "ck_portfolio_record_status",
        "portfolio_records",
        "status IN ('PENDING','REVISION_REQUIRED','APPROVED','PUBLISHED','REJECTED','WITHDRAWN')",
    )
    op.create_check_constraint(
        "ck_portfolio_record_policy_version", "portfolio_records", "policy_version > 0"
    )
    op.create_check_constraint(
        "ck_portfolio_record_destination", "portfolio_records", DESTINATIONS
    )
    op.create_check_constraint(
        "ck_portfolio_record_verification",
        "portfolio_records",
        "(status <> 'PUBLISHED' OR NOT verification_required) AND (status NOT IN ('PENDING','REVISION_REQUIRED','APPROVED','REJECTED') OR verification_required)",
    )
    op.drop_index("uq_portfolio_record_skill", table_name="portfolio_records")
    op.create_index(
        "uq_portfolio_record_skill",
        "portfolio_records",
        ["user_id", "skill_id"],
        unique=True,
        postgresql_where=sa.text(
            "kind = 'SKILL' AND status IN ('PENDING','REVISION_REQUIRED','APPROVED','PUBLISHED')"
        ),
    )
    bind = op.get_bind()
    for code, name in (
        (
            "portfolio_records.settings.read",
            "View skill and achievement verification settings",
        ),
        (
            "portfolio_records.settings.update",
            "Manage skill and achievement verification settings",
        ),
    ):
        bind.execute(
            sa.text(
                "INSERT INTO permissions (id,code,name,description,category,module,is_active) VALUES (:id,:code,:name,:description,'Organization & Administration','portfolio_records',true) ON CONFLICT (code) DO NOTHING"
            ),
            {
                "id": uuid.uuid4(),
                "code": code,
                "name": name,
                "description": "Manage verification requirements and reviewer routing.",
            },
        )
        bind.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='ADMIN' AND p.code=:code ON CONFLICT DO NOTHING"
            ),
            {"code": code},
        )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; policy snapshots and publication history must be retained."
    )
