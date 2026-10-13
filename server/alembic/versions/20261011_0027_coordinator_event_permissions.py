"""Grant event authoring and publication permissions to coordinators."""

import sqlalchemy as sa

from alembic import op

revision = "20261011_0027"
down_revision = "20261011_0026"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles AS r
            CROSS JOIN permissions AS p
            WHERE r.code IN ('CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR')
              AND p.code IN (
                  'events.read', 'events.create', 'events.update', 'events.publish'
              )
            ON CONFLICT DO NOTHING
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE permissions
            SET name = 'Publish or submit events',
                description = 'Publish school events directly or submit Dzongkhag events for approval.'
            WHERE code = 'events.publish'
            """
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            """
            DELETE FROM role_permissions AS rp
            USING roles AS r, permissions AS p
            WHERE rp.role_id = r.id
              AND rp.permission_id = p.id
              AND r.code IN ('CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR')
              AND p.code IN (
                  'events.read', 'events.create', 'events.update', 'events.publish'
              )
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE permissions
            SET name = 'Submit events for approval',
                description = 'Submit events for approval and publication.'
            WHERE code = 'events.publish'
            """
        )
    )
