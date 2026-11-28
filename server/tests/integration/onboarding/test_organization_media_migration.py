"""Address renames preserve data, composite FKs and archived text notes."""

import importlib.util
import json
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_organization_address_logo_migration_preserves_existing_values(workflow):
    w = workflow
    org = await flows.organization(w, "Existing address school")
    path = (
        Path(__file__).resolve().parents[3]
        / "alembic/versions/20261031_0059_organization_address_logos.py"
    )
    spec = importlib.util.spec_from_file_location("organization_media", path)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    def exercise(db):
        connection = db.connection()
        with Operations.context(MigrationContext.configure(connection)):
            # Reconstruct the previous schema only inside this rolled-back fixture.
            for table, field in migration.LOGOS.items():
                connection.execute(
                    text(f"ALTER TABLE {table} DROP COLUMN {field} CASCADE")
                )
            for table in ("organizations", "organization_registration_requests"):
                connection.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN legacy_address_text TEXT")
                )
                for old, new in [
                    ("address_country_id", "country_id"),
                    ("address_location_id", "location_id"),
                    ("legacy_address_text", "address_text"),
                ]:
                    connection.execute(
                        text(f"ALTER TABLE {table} RENAME COLUMN {old} TO {new}")
                    )
                connection.execute(
                    text(
                        f"ALTER INDEX ix_{table}_address_country_id RENAME TO ix_{table}_country_id"
                    )
                )
            connection.execute(
                text("UPDATE organizations SET address_text=:note WHERE id=:id"),
                {"note": "Historic street note", "id": org["id"]},
            )
            old = connection.execute(
                text(
                    "SELECT country_id,location_id,address_text FROM organizations WHERE id=:id"
                ),
                {"id": org["id"]},
            ).one()
            connection.execute(
                text(
                    "INSERT INTO profile_setup_drafts (id,user_id,version,step,data) VALUES (gen_random_uuid(),:user,1,'organization',CAST(:data AS jsonb))"
                ),
                {
                    "user": w["users"]["applicant"],
                    "data": json.dumps(
                        {
                            "personal": {},
                            "organization": {
                                "organizationAddress": "Unfinished legacy note"
                            },
                        }
                    ),
                },
            )
            migration.upgrade()
            new = connection.execute(
                text(
                    "SELECT address_country_id,address_location_id,legacy_address_text,logo_file_id FROM organizations WHERE id=:id"
                ),
                {"id": org["id"]},
            ).one()
            assert tuple(new[:3]) == tuple(old) and new.logo_file_id is None
            version, data = connection.execute(
                text(
                    "SELECT version,data FROM profile_setup_drafts WHERE user_id=:user"
                ),
                {"user": w["users"]["applicant"]},
            ).one()
            assert (
                version == 2
                and data["legacyOrganizationAddress"] == "Unfinished legacy note"
                and "organizationAddress" not in data["organization"]
            )
            inspector = inspect(connection)
            for table in ("organizations", "organization_registration_requests"):
                columns = {item["name"] for item in inspector.get_columns(table)}
                assert "address_text" not in columns and {
                    "address_country_id",
                    "address_location_id",
                    "logo_file_id",
                }.issubset(columns)
                pair = next(
                    fk
                    for fk in inspector.get_foreign_keys(table)
                    if len(fk["constrained_columns"]) == 2
                )
                assert pair["constrained_columns"] == [
                    "address_location_id",
                    "address_country_id",
                ]
                assert pair["options"]["ondelete"] == "RESTRICT"

    await w["db"].run_sync(exercise)
