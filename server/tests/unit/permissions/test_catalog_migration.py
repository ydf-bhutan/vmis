"""Exercise metadata updates against an in-memory database, never application data."""

import importlib.util
from pathlib import Path

import sqlalchemy as sa


def test_metadata_migration_preserves_ids_grants_and_manual_deactivation(monkeypatch):
    path = (
        Path(__file__).resolve().parents[3]
        / "alembic/versions/20261028_0049_review_permission_catalog.py"
    )
    spec = importlib.util.spec_from_file_location("review_permission_catalog", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    engine = sa.create_engine("sqlite://")
    with engine.begin() as connection:
        connection.connection.driver_connection.create_function(
            "now", 0, lambda: "2026-10-28 00:00:00"
        )
        connection.exec_driver_sql(
            "CREATE TABLE permissions (id TEXT PRIMARY KEY, code TEXT UNIQUE, name TEXT, description TEXT, category TEXT, module TEXT, is_active BOOLEAN, updated_at TEXT)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE role_permissions (role_id TEXT, permission_id TEXT)"
        )
        connection.exec_driver_sql(
            "INSERT INTO permissions (id,code,name,is_active) VALUES ('one','skills.read','Legacy',false), ('two','hours.verify','Legacy',true), ('three','skills.create','Legacy',true), ('custom','custom.local','Local name',true)"
        )
        connection.exec_driver_sql(
            "INSERT INTO role_permissions VALUES ('reviewer','one'), ('reviewer','two')"
        )
        grants_before = connection.exec_driver_sql(
            "SELECT * FROM role_permissions"
        ).all()
        monkeypatch.setattr(module.op, "get_bind", lambda: connection)
        module.upgrade()
        rows = {
            row.code: row
            for row in connection.exec_driver_sql(
                "SELECT * FROM permissions"
            ).mappings()
        }
        assert rows["skills.read"]["is_active"] == 0
        assert rows["hours.verify"]["is_active"] == 0
        assert rows["skills.create"]["is_active"] == 1
        assert rows["skills.create"]["description"]
        assert rows["custom.local"]["name"] == "Local name"
        assert (
            connection.exec_driver_sql("SELECT * FROM role_permissions").all()
            == grants_before
        )
        module.downgrade()
        assert (
            connection.exec_driver_sql(
                "SELECT is_active FROM permissions WHERE code='hours.verify'"
            ).scalar_one()
            == 0
        )
    engine.dispose()
