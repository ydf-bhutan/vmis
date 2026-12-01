"""Remove country codes while retaining Bhutan's programme identity."""

import sqlalchemy as sa

from alembic import op

revision = "20261129_0125"
down_revision = "20261129_0124"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "countries",
        sa.Column("is_bhutan", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute("UPDATE countries SET is_bhutan = true WHERE iso2 = 'BT'")
    op.create_index(
        "uq_countries_bhutan",
        "countries",
        ["is_bhutan"],
        unique=True,
        postgresql_where=sa.text("is_bhutan"),
    )
    op.execute("""
        CREATE OR REPLACE VIEW event_reporting_dzongkhags AS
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
        JOIN countries c ON c.id = l.country_id AND c.is_bhutan
    """)
    for column in ("iso2", "iso3", "numeric_code"):
        op.drop_column("countries", column)


def downgrade() -> None:
    raise RuntimeError("Restore the pre-migration backup to recover country codes")
