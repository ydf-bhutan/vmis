"""Add private programme reports and scoped routing permissions."""

import sqlalchemy as sa

from alembic import op

revision = "20261201_0146"
down_revision = "20261201_0145"
branch_labels = depends_on = None

GRANTS = (
    ("reports.cluster", "Submit cluster programme reports", "CLUSTER_COORDINATOR"),
    ("reports.district", "Submit Dzongkhag programme reports", "DZONGKHAG_COORDINATOR"),
    (
        "reports.district_inbox",
        "Review and forward cluster programme reports",
        "DZONGKHAG_COORDINATOR",
    ),
    ("reports.admin_inbox", "View submitted programme reports", "ADMIN"),
    ("reports.routing", "Manage programme report routing", "ADMIN"),
)


def upgrade():
    op.create_table(
        "programme_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "dzongkhag_id",
            sa.Uuid(),
            sa.ForeignKey("locations.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "submitted_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "file_id",
            sa.Uuid(),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("forwarded_at", sa.DateTime(timezone=True)),
        sa.Column(
            "forwarded_in_id",
            sa.Uuid(),
            sa.ForeignKey("programme_reports.id", ondelete="RESTRICT"),
        ),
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
        sa.CheckConstraint("date_from <= date_to", name="ck_programme_reports_period"),
        sa.CheckConstraint(
            "kind IN ('YVIA_PROGRESS','UPSHIFT_PROGRESS','UPSHIFT_CHECK_IN','ANNUAL_WORK_PLAN','DISTRICT_SUMMARY')",
            name="ck_programme_reports_kind",
        ),
        sa.CheckConstraint(
            "status IN ('WITH_DZONGKHAG','WITH_ADMIN')",
            name="ck_programme_reports_status",
        ),
    )
    for field in ("organization_id", "dzongkhag_id", "submitted_by_user_id", "status"):
        op.create_index(f"ix_programme_reports_{field}", "programme_reports", [field])
    routing = op.create_table(
        "programme_report_routing",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("mode", sa.String(24), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "id = 1 AND version >= 0", name="ck_programme_report_routing_identity"
        ),
        sa.CheckConstraint(
            "mode IN ('VIA_DZONGKHAG','DIRECT_TO_ADMIN')",
            name="ck_programme_report_routing_mode",
        ),
    )
    op.bulk_insert(routing, [{"id": 1, "mode": "VIA_DZONGKHAG", "version": 0}])
    connection = op.get_bind()
    for code, name, role in GRANTS:
        connection.execute(
            sa.text("""
            INSERT INTO permissions (id, code, name, description, category, module, is_active)
            VALUES (gen_random_uuid(), :code, :name, :description, 'Events & Reports', 'reports', true)
            ON CONFLICT (code) DO NOTHING
        """),
            {"code": code, "name": name, "description": name},
        )
        connection.execute(
            sa.text("""
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = :code
            WHERE r.code = :role AND r.is_active AND p.is_active
            ON CONFLICT DO NOTHING
        """),
            {"code": code, "role": role},
        )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM programme_reports)")):
        raise RuntimeError("Programme submissions must be retained")
    op.drop_table("programme_reports")
    op.drop_table("programme_report_routing")
