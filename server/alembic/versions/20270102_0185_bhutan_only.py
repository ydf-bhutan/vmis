"""Keep locations inside Bhutan: remove countries and nationality."""

import sqlalchemy as sa

from alembic import op

revision = "20270102_0185"
down_revision = "20270101_0184"
branch_labels = depends_on = None

ABROAD = "SELECT id FROM countries WHERE NOT is_bhutan"

# Each of these must be empty: only an administrator can decide what to do.
OPEN_DECISIONS = {
    "Organizations / Institutions outside Bhutan": f"""
        SELECT id FROM organizations WHERE address_country_id IN ({ABROAD})
    """,
    "Organization / Institution requests outside Bhutan": f"""
        SELECT id FROM organization_registration_requests
        WHERE address_country_id IN ({ABROAD})
    """,
    "Organizations / Institutions with the same name, type and location": """
        SELECT min(id::text) FROM organizations
        GROUP BY organization_type_id, address_location_id, lower(btrim(name))
        HAVING count(*) > 1
    """,
    "open requests with the same applicant, name, type and location": """
        SELECT min(id::text) FROM organization_registration_requests
        WHERE status IN ('PENDING', 'REVISION_REQUIRED')
        GROUP BY applicant_user_id, organization_type_id, address_location_id,
                 lower(btrim(organization_name))
        HAVING count(*) > 1
    """,
}

# The view and the cache triggers name columns that are dropped below.
REPORTING_DZONGKHAGS = """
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
"""
NETWORK_COLUMNS = {
    "locations": "id, parent_id, name, location_type_id, is_active",
    "user_profiles": "user_id, programme_id, current_location_id, gender",
    "organizations": "id, address_location_id, status, organization_type_id",
}


def stop_for_open_decisions() -> None:
    connection = op.get_bind()
    found = []
    for label, query in OPEN_DECISIONS.items():
        count = connection.scalar(sa.text(f"SELECT count(*) FROM ({query}) AS found"))
        if count:
            found.append(f"{count} {label}")
    if found:
        raise RuntimeError(
            f"Nothing was changed. Correct or delete these first: {'; '.join(found)}."
        )


def move_data_to_bhutan() -> None:
    # People of another nationality were never asked about a CID.
    op.execute(f"""
        UPDATE user_profiles SET cid_status = 'NO_CID'
        WHERE cid_status IS NULL AND nationality_country_id IN ({ABROAD})
    """)
    op.execute(f"""
        UPDATE user_profiles SET current_location_id = NULL
        WHERE current_location_id IN (
            SELECT id FROM locations WHERE country_id IN ({ABROAD})
        )
    """)
    op.execute("""
        UPDATE profile_setup_drafts SET data = (
            data #- '{personal,nationalityCountryId}' #- '{personal,country}'
                 #- '{personal,address}' #- '{organization,requestLocation,country}'
                 #- '{organization,requestLocation,countryCode}'
        )
    """)
    op.execute("""
        UPDATE coordinator_application_drafts SET data = data - 'country' - 'countryCode'
        WHERE data ?| ARRAY['country', 'countryCode']
    """)
    op.execute("""
        UPDATE shortlist_selection_runs SET
            criteria = criteria - 'country_id',
            criteria_labels = criteria_labels - 'country_id'
        WHERE criteria ? 'country_id' OR criteria_labels ? 'country_id'
    """)


def drop_country_keys() -> None:
    """Drop every key and index that contains a country, before the columns."""
    for table, names in {
        "user_profiles": (
            "fk_user_profiles_location_country",
            "fk_user_profiles_country",
            "fk_profile_nationality_country",
        ),
        "organizations": (
            "fk_organizations_location_country",
            "fk_organizations_country",
        ),
        "organization_registration_requests": (
            "fk_org_requests_location_country",
            "fk_organization_registration_requests_country",
        ),
        "locations": (
            "fk_locations_parent_country",
            "fk_locations_type_country",
            "locations_country_id_fkey",
            "uq_locations_id_country",
        ),
        "location_types": (
            "location_types_country_id_fkey",
            "uq_location_types_id_country",
            "uq_location_types_country_code",
        ),
    }.items():
        for name in names:
            op.drop_constraint(name, table)
    for name in (
        "ix_user_profiles_current_country_id",
        "ix_organizations_address_country_id",
        "uq_organizations_identity",
        "ix_organization_registration_requests_address_country_id",
        "uq_org_requests_active",
        "ix_locations_country_id",
        "ix_locations_country_type",
        "ix_locations_country_active",
        "uq_locations_root_name",
        "uq_locations_sibling_name",
        "ix_location_types_country_id",
        "ix_location_types_country_level",
        "ix_location_types_country_active",
    ):
        op.drop_index(name)


def delete_places_abroad() -> None:
    # Any other record that still points to one of these stops the upgrade.
    op.execute(f"DELETE FROM locations WHERE country_id IN ({ABROAD})")
    op.execute(f"""
        DELETE FROM location_type_parent_rules WHERE child_type_id IN (
            SELECT id FROM location_types WHERE country_id IN ({ABROAD})
        )
    """)
    op.execute(f"DELETE FROM location_types WHERE country_id IN ({ABROAD})")


def drop_countries() -> None:
    for table, columns in {
        "user_profiles": (
            "nationality_country_id",
            "current_country_id",
            "current_address_details",
        ),
        "organizations": ("address_country_id",),
        "organization_registration_requests": ("address_country_id",),
        "locations": ("country_id",),
        "location_types": ("country_id",),
    }.items():
        for column in columns:
            op.drop_column(table, column)
    op.drop_table("countries")


def add_location_keys() -> None:
    op.create_unique_constraint("uq_location_types_code", "location_types", ["code"])
    op.create_foreign_key(
        "fk_locations_type",
        "locations",
        "location_types",
        ["location_type_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_locations_parent",
        "locations",
        "locations",
        ["parent_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "uq_locations_root_name",
        "locations",
        ["location_type_id", sa.text("lower(btrim(name))")],
        unique=True,
        postgresql_where=sa.text("parent_id IS NULL"),
    )
    op.create_index(
        "uq_locations_sibling_name",
        "locations",
        ["parent_id", "location_type_id", sa.text("lower(btrim(name))")],
        unique=True,
        postgresql_where=sa.text("parent_id IS NOT NULL"),
    )
    op.create_index(
        "uq_organizations_identity",
        "organizations",
        ["organization_type_id", "address_location_id", sa.text("lower(btrim(name))")],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_index(
        "uq_org_requests_active",
        "organization_registration_requests",
        [
            "applicant_user_id",
            "organization_type_id",
            "address_location_id",
            sa.text("lower(btrim(organization_name))"),
        ],
        unique=True,
        postgresql_nulls_not_distinct=True,
        postgresql_where=sa.text("status IN ('PENDING','REVISION_REQUIRED')"),
    )


def upgrade() -> None:
    stop_for_open_decisions()
    move_data_to_bhutan()
    op.execute(REPORTING_DZONGKHAGS)
    for table in NETWORK_COLUMNS:
        op.execute(f"DROP TRIGGER read_cache_network_revision ON {table}")
    drop_country_keys()
    delete_places_abroad()
    drop_countries()
    add_location_keys()
    for table, columns in NETWORK_COLUMNS.items():
        op.execute(f"""
            CREATE TRIGGER read_cache_network_revision
            AFTER INSERT OR UPDATE OF {columns} OR DELETE OR TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION queue_read_cache_revision('network')
        """)
    # Cached public numbers still hold the old response shape.
    op.execute("""
        UPDATE read_cache_revisions SET revision = gen_random_uuid()
        WHERE domain = 'network'
    """)


def downgrade() -> None:
    raise RuntimeError("Restore the pre-migration backup to recover countries")
