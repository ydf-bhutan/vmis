"""Track changes to cached public projections in the same transaction."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261213_0149"
down_revision = "20261212_0148"
branch_labels = depends_on = None

# UPDATE OF lists the inputs to the projections. Inserts, deletes and truncation
# are always covered, including changes made by workers, seeders and direct SQL.
DEPENDENCIES = {
    "network": {
        "countries": "id, is_bhutan",
        "locations": "id, country_id, parent_id, name, location_type_id, is_active",
        "location_types": "id, code",
        "user_profiles": "user_id, programme_id, current_country_id, current_location_id, gender",
        "users": "id, status, deleted_at",
        "organizations": "id, address_country_id, address_location_id, status, organization_type_id",
        "organization_types": "id, code",
        "organization_coordinator_assignments": "user_id, organization_id, is_active, ended_at",
        "administrative_area_coordinator_assignments": "user_id, administrative_area_id, is_active, ended_at",
        "events": "id, status, published_at, visibility_scope",
        "event_dzongkhags": "event_id, dzongkhag_id",
    },
    "resources": {
        "resources": None,
        "resource_attachments": "resource_id",
        "resource_categories": None,
    },
    "qualifications": {"qualifications": None},
}


def upgrade():
    op.create_table(
        "read_cache_revisions",
        sa.Column("domain", sa.String(32), primary_key=True),
        sa.Column("shard", sa.SmallInteger, primary_key=True),
        sa.Column("revision", sa.Uuid, nullable=False),
    )
    op.create_table(
        "read_cache_changes",
        sa.Column(
            "transaction_id", sa.BigInteger, primary_key=True, autoincrement=False
        ),
        sa.Column("domains", postgresql.ARRAY(sa.String(32)), nullable=False),
    )
    op.execute("""
        INSERT INTO read_cache_revisions (domain, shard, revision)
        SELECT domain, shard, gen_random_uuid()
        FROM (VALUES ('network'), ('resources'), ('qualifications')) AS domains(domain)
        CROSS JOIN generate_series(0, 31) AS shards(shard)
    """)
    op.execute("""
        CREATE FUNCTION queue_read_cache_revision() RETURNS trigger
        LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
        BEGIN
            INSERT INTO read_cache_changes AS pending (transaction_id, domains)
            VALUES (pg_current_xact_id()::text::bigint, ARRAY[TG_ARGV[0]])
            ON CONFLICT (transaction_id) DO UPDATE
                SET domains = array_append(pending.domains, TG_ARGV[0])
                WHERE NOT TG_ARGV[0] = ANY(pending.domains);
            RETURN NULL;
        END;
        $$
    """)
    # Defer shared row locks until commit, after ordinary business writes.
    # Lock in a consistent order when one transaction touches multiple domains.
    op.execute("""
        CREATE FUNCTION bump_read_cache_revisions() RETURNS trigger
        LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
        DECLARE
            affected varchar(32)[];
            writer_shard smallint := pg_backend_pid() % 32;
        BEGIN
            DELETE FROM read_cache_changes
            WHERE transaction_id = NEW.transaction_id
            RETURNING domains INTO affected;

            PERFORM domain FROM read_cache_revisions
            WHERE domain = ANY(affected) AND shard = writer_shard
            ORDER BY domain FOR UPDATE;

            UPDATE read_cache_revisions
            SET revision = gen_random_uuid()
            WHERE domain = ANY(affected) AND shard = writer_shard;
            RETURN NULL;
        END;
        $$
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER commit_read_cache_revisions
        AFTER INSERT ON read_cache_changes DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION bump_read_cache_revisions()
    """)
    for domain, tables in DEPENDENCIES.items():
        for table, columns in tables.items():
            update = f"UPDATE OF {columns}" if columns else "UPDATE"
            op.execute(f"""
                CREATE TRIGGER read_cache_{domain}_revision
                AFTER INSERT OR {update} OR DELETE OR TRUNCATE ON {table}
                FOR EACH STATEMENT EXECUTE FUNCTION queue_read_cache_revision('{domain}')
            """)


def downgrade():
    for domain, tables in DEPENDENCIES.items():
        for table in tables:
            op.execute(f"DROP TRIGGER read_cache_{domain}_revision ON {table}")
    op.drop_table("read_cache_changes")
    op.execute("DROP FUNCTION bump_read_cache_revisions()")
    op.execute("DROP FUNCTION queue_read_cache_revision()")
    op.drop_table("read_cache_revisions")
