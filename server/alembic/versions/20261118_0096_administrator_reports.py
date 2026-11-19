"""Activate role-based operational reporting and its review workflow."""

import sqlalchemy as sa

from alembic import op

revision = "20261118_0096"
down_revision = "20261113_0095"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_reports",
        sa.Column("status", sa.String(20), nullable=False, server_default="SUBMITTED"),
    )
    op.add_column(
        "event_reports",
        sa.Column(
            "workflow_stage",
            sa.String(30),
            nullable=False,
            server_default="ADMIN_REVIEW",
        ),
    )
    op.add_column(
        "event_reports", sa.Column("returned_from_stage", sa.String(30), nullable=True)
    )
    op.add_column(
        "event_reports", sa.Column("review_comment", sa.Text(), nullable=True)
    )
    op.add_column(
        "event_reports",
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "event_reports",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_event_reports_workflow_status",
        "event_reports",
        "status IN ('DRAFT','SUBMITTED','RETURNED','APPROVED')",
    )
    op.create_check_constraint(
        "ck_event_reports_workflow_stage",
        "event_reports",
        "workflow_stage IN ('DRAFT','DZONGKHAG_REVIEW','ADMIN_REVIEW','COMPLETE')",
    )
    op.drop_constraint("ck_event_reports_summary", "event_reports", type_="check")
    op.drop_constraint("ck_event_reports_results", "event_reports", type_="check")
    op.create_check_constraint(
        "ck_event_reports_summary",
        "event_reports",
        "length(btrim(event_summary)) BETWEEN 0 AND 500000",
    )
    op.create_check_constraint(
        "ck_event_reports_results",
        "event_reports",
        "length(btrim(results_challenges)) BETWEEN 0 AND 500000",
    )
    op.create_index(
        "ix_event_reports_workflow", "event_reports", ["status", "workflow_stage"]
    )
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            UPDATE permissions
            SET name = 'View reports',
                description = 'View authorized operational reports.',
                category = 'Organization & Administration',
                module = 'reports',
                is_active = true
            WHERE code = 'reports.read'
            """
        )
    )
    connection.execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r CROSS JOIN permissions p
            WHERE r.code IN ('ADMIN', 'CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR')
              AND p.code = 'reports.read'
            ON CONFLICT DO NOTHING
            """
        )
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            DELETE FROM role_permissions
            WHERE role_id IN (
                SELECT id FROM roles
                WHERE code IN ('ADMIN', 'CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR')
            )
              AND permission_id IN (SELECT id FROM permissions WHERE code = 'reports.read')
            """
        )
    )
    op.drop_index("ix_event_reports_workflow", table_name="event_reports")
    op.drop_constraint(
        "ck_event_reports_workflow_stage", "event_reports", type_="check"
    )
    op.drop_constraint(
        "ck_event_reports_workflow_status", "event_reports", type_="check"
    )
    op.drop_constraint("ck_event_reports_summary", "event_reports", type_="check")
    op.drop_constraint("ck_event_reports_results", "event_reports", type_="check")
    op.create_check_constraint(
        "ck_event_reports_summary",
        "event_reports",
        "length(btrim(event_summary)) BETWEEN 1 AND 500000",
    )
    op.create_check_constraint(
        "ck_event_reports_results",
        "event_reports",
        "length(btrim(results_challenges)) BETWEEN 1 AND 500000",
    )
    op.drop_column("event_reports", "reviewed_at")
    op.drop_column("event_reports", "reviewed_by_user_id")
    op.drop_column("event_reports", "review_comment")
    op.drop_column("event_reports", "returned_from_stage")
    op.drop_column("event_reports", "workflow_stage")
    op.drop_column("event_reports", "status")
    connection.execute(
        sa.text(
            """
            UPDATE permissions
            SET category = 'Unavailable features', is_active = false
            WHERE code = 'reports.read'
            """
        )
    )
