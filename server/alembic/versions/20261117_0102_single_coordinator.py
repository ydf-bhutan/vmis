"""Enforce one active coordinator per target, without changing assignments."""

import sqlalchemy as sa

from alembic import op

revision = "20261117_0102"
down_revision = "20261117_0101"
branch_labels = depends_on = None


def upgrade() -> None:
    # Lock both tables before checking so no concurrent insert can invalidate the audit.
    op.execute(
        "LOCK TABLE organization_coordinator_assignments, administrative_area_coordinator_assignments IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("""DO $$ BEGIN
      IF EXISTS (SELECT 1 FROM organization_coordinator_assignments WHERE is_active GROUP BY organization_id HAVING count(*) > 1)
         OR EXISTS (SELECT 1 FROM administrative_area_coordinator_assignments WHERE is_active GROUP BY administrative_area_id HAVING count(*) > 1) THEN
        RAISE EXCEPTION 'Multiple active coordinators exist for an Organization / Institution or Dzongkhag. Resolve those assignments before upgrading.';
      END IF;
    END $$""")
    op.drop_index(
        "uq_org_assignment_primary", table_name="organization_coordinator_assignments"
    )
    op.drop_index(
        "uq_area_assignment_primary",
        table_name="administrative_area_coordinator_assignments",
    )
    op.drop_column("organization_coordinator_assignments", "is_primary")
    op.drop_column("administrative_area_coordinator_assignments", "is_primary")
    op.drop_column("onboarding_review_policy", "allow_multiple_coordinators")
    op.create_index(
        "uq_org_assignment_active_target",
        "organization_coordinator_assignments",
        ["organization_id"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )
    op.create_index(
        "uq_area_assignment_active_target",
        "administrative_area_coordinator_assignments",
        ["administrative_area_id"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup before reversing coordinator assignment history."
    )
