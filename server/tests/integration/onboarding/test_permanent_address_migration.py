"""Column renames retain selected geography, notes, indexes and foreign keys."""

import importlib.util
import uuid
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_permanent_address_migration_preserves_existing_data(workflow):
    w = workflow
    versions = Path(__file__).resolve().parents[3] / "alembic/versions"

    def load_migration(name: str, filename: str):
        spec = importlib.util.spec_from_file_location(name, versions / filename)
        assert spec and spec.loader
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        return migration

    current_migration = load_migration(
        "current_address",
        "20261102_0068_rename_permanent_address_to_current.py",
    )
    permanent_migration = load_migration(
        "permanent_address",
        "20261030_0055_structured_permanent_address.py",
    )

    def exercise(db):
        connection = db.connection()
        area = uuid.UUID(w["area"])
        country = connection.scalar(
            text("SELECT country_id FROM locations WHERE id=:id"), {"id": area}
        )
        params = {
            "user": w["users"]["volunteer"],
            "country": country,
            "area": area,
            "note": "Existing address note",
        }
        # DDL and data are rolled back by the disposable workflow fixture.
        with Operations.context(MigrationContext.configure(connection)):
            current_migration.downgrade()
            permanent_migration.downgrade()
            connection.execute(
                text(
                    "UPDATE user_profiles SET country_id=:country, location_id=:area, address_text=:note WHERE user_id=:user"
                ),
                params,
            )
            permanent_migration.upgrade()
            stored = connection.execute(
                text(
                    "SELECT permanent_country_id, permanent_location_id, permanent_address_details FROM user_profiles WHERE user_id=:user"
                ),
                params,
            ).one()
            assert stored == (country, area, params["note"])
            inspector = inspect(connection)
            indexes = {
                index["name"]: index["column_names"]
                for index in inspector.get_indexes("user_profiles")
            }
            assert indexes["ix_user_profiles_permanent_country_id"] == [
                "permanent_country_id"
            ]
            assert indexes["ix_user_profiles_permanent_location_id"] == [
                "permanent_location_id"
            ]
            pair = next(
                fk
                for fk in inspector.get_foreign_keys("user_profiles")
                if fk["name"] == "fk_user_profiles_location_country"
            )
            assert pair["constrained_columns"] == [
                "permanent_location_id",
                "permanent_country_id",
            ]
            assert pair["options"]["ondelete"] == "RESTRICT"

            current_migration.upgrade()
            stored_current = connection.execute(
                text(
                    "SELECT current_country_id, current_location_id, current_address_details FROM user_profiles WHERE user_id=:user"
                ),
                params,
            ).one()
            assert stored_current == (country, area, params["note"])
            current_indexes = {
                index["name"]: index["column_names"]
                for index in inspect(connection).get_indexes("user_profiles")
            }
            assert current_indexes["ix_user_profiles_current_country_id"] == [
                "current_country_id"
            ]
            assert current_indexes["ix_user_profiles_current_location_id"] == [
                "current_location_id"
            ]
            current_pair = next(
                fk
                for fk in inspect(connection).get_foreign_keys("user_profiles")
                if fk["name"] == "fk_user_profiles_location_country"
            )
            assert current_pair["constrained_columns"] == [
                "current_location_id",
                "current_country_id",
            ]
            assert current_pair["options"]["ondelete"] == "RESTRICT"

    await w["db"].run_sync(exercise)
