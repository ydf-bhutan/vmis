"""Add Gross National Happiness pillars and SDG catalogs."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.db.migration_compat import archive_conflicting_table

revision = "20261009_0023"
down_revision = "20261008_0022"
branch_labels = depends_on = None


def upgrade() -> None:
    for table, column in (
        ("gnh_pillars", "code"),
        ("sdgs", "goal_number"),
        ("focus_areas", "code"),
    ):
        archive_conflicting_table(op.get_bind(), table, column)
    op.create_table(
        "gnh_pillars",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("code ~ '^[A-Z][A-Z0-9_]*$'", name="ck_gnh_pillars_code"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_gnh_pillars_name"),
        sa.CheckConstraint("description IS NULL OR length(description) <= 1500", name="ck_gnh_pillars_description"),
        sa.UniqueConstraint("code", name="uq_gnh_pillars_code"),
    )
    op.create_index("uq_gnh_pillars_name_lower", "gnh_pillars", [sa.text("lower(btrim(name))")], unique=True)

    op.create_table(
        "sdgs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("goal_number", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("goal_number > 0", name="ck_sdgs_goal_number"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_sdgs_name"),
        sa.CheckConstraint("description IS NULL OR length(description) <= 1500", name="ck_sdgs_description"),
        sa.UniqueConstraint("goal_number", name="uq_sdgs_goal_number"),
    )
    op.create_index("uq_sdgs_name_lower", "sdgs", [sa.text("lower(btrim(name))")], unique=True)

    op.create_table(
        "focus_areas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("code ~ '^[A-Z][A-Z0-9_]*$'", name="ck_focus_areas_code"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_focus_areas_name"),
        sa.CheckConstraint("description IS NULL OR length(description) <= 1500", name="ck_focus_areas_description"),
        sa.UniqueConstraint("code", name="uq_focus_areas_code"),
    )
    op.create_index("uq_focus_areas_name_lower", "focus_areas", [sa.text("lower(btrim(name))")], unique=True)

    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("category", sa.String()),
        sa.column("module", sa.String()),
    )
    for resource, title in (
        ("gnh_pillars", "GNH pillars"),
        ("sdgs", "SDGs"),
        ("focus_areas", "focus areas"),
    ):
        for action, label, description in (
            ("read", "View", "Read the catalog of"),
            ("create", "Create", "Add new"),
            ("update", "Edit", "Change names and descriptions of"),
            ("deactivate", "Activate or deactivate", "Change availability of"),
            ("delete", "Delete", "Permanently delete unused"),
        ):
            code = f"{resource}.{action}"
            op.execute(
                postgresql.insert(permissions)
                .values(
                    id=uuid.uuid4(),
                    code=code,
                    name=f"{label} {title}",
                    description=f"{description} {title}.",
                    category="Categories & Frameworks",
                    module=resource,
                )
                .on_conflict_do_nothing(index_elements=["code"])
            )
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id) "
                    "SELECT r.id, p.id FROM roles r CROSS JOIN permissions p "
                    f"WHERE r.code = 'ADMIN' AND p.code = '{code}' ON CONFLICT DO NOTHING"
                )
            )


def downgrade() -> None:
    codes = ",".join(
        f"'{resource}.{action}'"
        for resource in ("gnh_pillars", "sdgs", "focus_areas")
        for action in ("read", "create", "update", "deactivate", "delete")
    )
    op.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission_id IN "
            f"(SELECT id FROM permissions WHERE code IN ({codes}))"
        )
    )
    op.execute(sa.text(f"DELETE FROM permissions WHERE code IN ({codes})"))
    op.drop_table("focus_areas")
    op.drop_table("sdgs")
    op.drop_table("gnh_pillars")
