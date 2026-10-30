"""Give existing coordinators additive participation access without changing eligibility."""

from alembic import op

revision = "20261029_0050"
down_revision = "20261028_0049"
branch_labels = depends_on = None


def upgrade() -> None:
    # Public self-enrollment already grants this role. Preserve explicit volunteer
    # expiry and all existing joins; do not infer verified consent or affiliation.
    op.execute("""
        INSERT INTO user_roles (user_id, role_id, assigned_by_user_id)
        SELECT DISTINCT ur.user_id, volunteer.id, CAST(NULL AS uuid)
        FROM user_roles ur
        JOIN roles coordinator ON coordinator.id = ur.role_id
        JOIN users u ON u.id = ur.user_id
        CROSS JOIN roles volunteer
        WHERE coordinator.code IN ('CLUSTER_COORDINATOR','DZONGKHAG_COORDINATOR','COORDINATOR')
          AND coordinator.is_active AND (ur.expires_at IS NULL OR ur.expires_at > now())
          AND u.status = 'ACTIVE' AND u.deleted_at IS NULL
          AND volunteer.code = 'VOLUNTEER' AND volunteer.is_active
        ON CONFLICT (user_id, role_id) DO NOTHING
    """)


def downgrade() -> None:
    # Enrollment may subsequently be used independently of the appointment.
    # Never revoke participation as a side effect of rolling back application code.
    pass
