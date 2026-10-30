"""Live PostgreSQL proof for canonical metadata, foreign keys and hierarchy links."""

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from app.db.base import Base
from app.db.models import register_models

pytestmark = pytest.mark.asyncio


async def test_migrated_schema_matches_the_complete_model_registry(db_session):
    register_models()

    def compare(db):
        connection = db.connection()
        context = MigrationContext.configure(
            connection,
            opts={
                "compare_type": True,
                "include_object": lambda obj, name, kind, reflected, comparison: (
                    not (kind == "table" and name.startswith("legacy_"))
                ),
            },
        )
        differences = compare_metadata(context, Base.metadata)
        assert not differences, repr(differences)

    await db_session.run_sync(compare)


async def test_all_canonical_foreign_keys_are_validated_and_have_no_orphans(db_session):
    register_models()
    unvalidated = list(
        await db_session.execute(
            text(
                "SELECT conrelid::regclass::text, conname FROM pg_constraint WHERE connamespace='public'::regnamespace AND NOT convalidated"
            )
        )
    )
    assert not unvalidated

    def constraints(db):
        connection = db.connection()
        inspector = inspect(connection)
        quote = connection.dialect.identifier_preparer.quote
        checked = 0
        for table_name in Base.metadata.tables:
            for fk in inspector.get_foreign_keys(table_name):
                # PostgreSQL's MATCH SIMPLE permits a composite link with any
                # NULL part. Check the same non-NULL rows the FK protects.
                populated = " AND ".join(
                    f"source.{quote(column)} IS NOT NULL"
                    for column in fk["constrained_columns"]
                )
                matches = " AND ".join(
                    f"source.{quote(source)}=target.{quote(target)}"
                    for source, target in zip(
                        fk["constrained_columns"], fk["referred_columns"], strict=True
                    )
                )
                count = connection.scalar(
                    text(
                        f"SELECT count(*) FROM {quote(table_name)} source WHERE {populated} AND NOT EXISTS (SELECT 1 FROM {quote(fk['referred_table'])} target WHERE {matches})"
                    )
                )
                assert count == 0, f"Orphans under {table_name}.{fk['name']}"
                checked += 1
        assert checked > 0

    await db_session.run_sync(constraints)


async def test_location_hierarchy_has_no_cycles(db_session):
    cycles = await db_session.scalar(
        text("""
        WITH RECURSIVE ancestry AS (
          SELECT id, parent_id, ARRAY[id] AS visited, false AS cycle
          FROM locations
          UNION ALL
          SELECT parent.id, parent.parent_id, ancestry.visited || parent.id,
                 parent.id = ANY(ancestry.visited)
          FROM ancestry JOIN locations parent ON parent.id = ancestry.parent_id
          WHERE NOT ancestry.cycle
        ) SELECT count(*) FROM ancestry WHERE cycle
    """)
    )
    assert cycles == 0
