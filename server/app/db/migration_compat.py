"""Compatibility helpers for the two already published local migration histories.

These functions use SQLAlchemy Core, never the application's evolving ORM models.
Legacy catalogs are retained as migration archives, not application data sources.
"""

import json
from pathlib import Path
from uuid import UUID

import sqlalchemy as sa


def columns(connection, table):
    return {item["name"] for item in sa.inspect(connection).get_columns(table)}


def archive_minimal_catalog(connection, table, canonical_column):
    if sa.inspect(connection).has_table(table) and canonical_column not in columns(
        connection, table
    ):
        connection.execute(sa.text(f'ALTER TABLE "{table}" RENAME TO "legacy_{table}"'))


def has_canonical_table(connection, table, canonical_column):
    return sa.inspect(connection).has_table(table) and canonical_column in columns(
        connection, table
    )


def archive_conflicting_table(connection, table, canonical_column):
    inspector = sa.inspect(connection)
    if not inspector.has_table(table) or canonical_column in columns(connection, table):
        return
    archive = f"legacy_{table}"
    if inspector.has_table(archive):
        raise RuntimeError(f"Cannot archive {table}: {archive} already exists")
    # Renaming a table leaves index names occupied, including the primary key.
    indexes = {index["name"] for index in inspector.get_indexes(table)}
    indexes.update(
        constraint["name"] for constraint in inspector.get_unique_constraints(table)
    )
    primary_key = inspector.get_pk_constraint(table)["name"]
    if primary_key:
        indexes.add(primary_key)
    quote = connection.dialect.identifier_preparer.quote
    connection.execute(
        sa.text(f"ALTER TABLE {quote(table)} RENAME TO {quote(archive)}")
    )
    for index in sorted(indexes):
        connection.execute(
            sa.text(f"ALTER INDEX {quote(index)} RENAME TO {quote(f'legacy_{index}')}")
        )


def import_countries(connection):
    if not sa.inspect(connection).has_table("legacy_countries"):
        return
    dataset = json.loads(
        (Path(__file__).parents[1] / "seeders/data/countries.json").read_text()
    )
    names = {
        name.casefold(): row
        for row in dataset
        for name in (row["name"], row.get("official_name"))
        if name
    }
    for old in connection.execute(sa.text("SELECT * FROM legacy_countries")).mappings():
        row = names.get(old["name"].strip().casefold())
        if not row:
            raise RuntimeError(
                f"Cannot map legacy country {old['id']} to ISO codes; migration rolled back. Correct its name before upgrading."
            )
        connection.execute(
            sa.text("""INSERT INTO countries
            (id, name, iso2, iso3, numeric_code, official_name, is_active, created_at, structured_locations_enabled)
            VALUES (:id,:name,:iso2,:iso3,:numeric_code,:official_name,:is_active,:created_at,:structured)
            ON CONFLICT (iso2) DO NOTHING"""),
            dict(
                row,
                id=old["id"],
                name=old["name"],
                is_active=old["is_active"],
                created_at=old["created_at"],
                structured=row["iso2"] == "BT",
            ),
        )


def import_organizations(connection):
    if not sa.inspect(connection).has_table("legacy_organizations"):
        return
    type_id = UUID("56e677a0-79be-511f-a67f-d0d917692337")
    connection.execute(
        sa.text("""INSERT INTO organization_types (id,code,name)
        VALUES (:id,'OTHER','Other') ON CONFLICT (code) DO NOTHING"""),
        {"id": type_id},
    )
    type_id = connection.scalar(
        sa.text("SELECT id FROM organization_types WHERE code='OTHER'")
    )
    connection.execute(
        sa.text("""INSERT INTO organizations (id,organization_type_id,name,status,created_at)
        SELECT id,:type_id,name,CASE WHEN is_active THEN 'ACTIVE' ELSE 'SUSPENDED' END,created_at
        FROM legacy_organizations ON CONFLICT DO NOTHING"""),
        {"type_id": type_id},
    )
