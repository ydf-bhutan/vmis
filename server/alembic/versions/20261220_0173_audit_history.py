"""Persist historical audit identities and an opt-in audit retention policy."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261220_0173"
down_revision = "20261220_0172"
branch_labels = depends_on = None

PERMISSIONS = (
    (
        "audit_logs.export",
        "Export audit logs",
        "Export the current filtered page of restricted audit records",
    ),
    (
        "audit_logs.retention.manage",
        "Manage audit log retention",
        "Preview and manage automatic audit log cleanup",
    ),
)


def upgrade() -> None:
    for fk in sa.inspect(op.get_bind()).get_foreign_keys("audit_logs"):
        if fk["constrained_columns"] == ["actor_user_id"]:
            op.drop_constraint(fk["name"], "audit_logs", type_="foreignkey")
    op.add_column("audit_logs", sa.Column("actor_type", sa.String(12)))
    op.add_column("audit_logs", sa.Column("actor_snapshot", JSONB()))
    op.add_column("audit_logs", sa.Column("target_snapshot", JSONB()))
    op.add_column("audit_logs", sa.Column("outcome", sa.String(12)))
    op.add_column("audit_logs", sa.Column("reason_code", sa.String(80)))
    op.add_column("audit_logs", sa.Column("correlation_id", sa.Uuid()))
    op.create_index(
        "ix_audit_actor_time", "audit_logs", ["actor_user_id", "created_at"]
    )
    op.create_index("ix_audit_target_time", "audit_logs", ["entity_id", "created_at"])
    op.create_index("ix_audit_outcome_time", "audit_logs", ["outcome", "created_at"])
    op.create_table(
        "audit_retention_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("schedule", sa.String(12), nullable=False),
        sa.Column("next_run_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "id = 1 AND version > 0 AND retention_days BETWEEN 7 AND 3650",
            name="ck_audit_retention_settings",
        ),
    )
    op.create_table(
        "audit_cleanup_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column(
            "scheduled_for", sa.DateTime(timezone=True), nullable=False, unique=True
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cutoff", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("deleted_count", sa.Integer(), nullable=False),
        sa.Column("failure_code", sa.String(80)),
    )
    op.create_index(
        "ix_audit_cleanup_status_time", "audit_cleanup_runs", ["status", "started_at"]
    )
    table = sa.table(
        "permissions",
        sa.column("id"),
        sa.column("code"),
        sa.column("name"),
        sa.column("description"),
        sa.column("category"),
        sa.column("module"),
        sa.column("is_active"),
    )
    for code, name, description in PERMISSIONS:
        from sqlalchemy.dialects.postgresql import insert

        op.execute(
            insert(table)
            .values(
                id=sa.func.gen_random_uuid(),
                code=code,
                name=name,
                description=description,
                category="Settings & Catalogs",
                module="audit_logs",
                is_active=True,
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'ADMIN' AND p.code IN ('audit_logs.export', 'audit_logs.retention.manage')
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    # Removing snapshot columns would destroy audit evidence, including actor IDs
    # for physically removed accounts. Roll back the application on this schema.
    raise RuntimeError("Audit history requires a forward migration or backup restore")
