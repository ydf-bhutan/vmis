"""Resolve reporting districts independently of the registration audience."""

from alembic import op

revision = "20261120_0112"
down_revision = "20261119_0111"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE VIEW event_reporting_dzongkhags AS
        WITH RECURSIVE organization_locations AS (
            SELECT o.id AS organization_id, l.id, l.parent_id, l.location_type_id
            FROM organizations o
            JOIN locations l ON l.id = o.address_location_id
            UNION
            SELECT tree.organization_id, parent.id, parent.parent_id, parent.location_type_id
            FROM organization_locations tree
            JOIN locations parent ON parent.id = tree.parent_id
        )
        SELECT event_id, dzongkhag_id FROM event_dzongkhags
        UNION
        SELECT eo.event_id, location.id
        FROM event_organizations eo
        JOIN organization_locations location ON location.organization_id = eo.organization_id
        JOIN location_types lt ON lt.id = location.location_type_id AND lt.code = 'DZONGKHAG'
        JOIN locations l ON l.id = location.id
        JOIN countries c ON c.id = l.country_id AND c.iso2 = 'BT'
    """)


def downgrade() -> None:
    op.execute("DROP VIEW event_reporting_dzongkhags")
