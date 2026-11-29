"""Permission migration compiles offline and never modifies catalog data."""

import importlib.util
from io import StringIO
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.modules.permissions.catalog import effective_permissions
from app.seeders.seed_rbac import PERMISSIONS, ROLE_PERMISSIONS


def sql_for(direction):
    path = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/20261028_0048_catalog_delete_permissions.py"
    )
    spec = importlib.util.spec_from_file_location("catalog_delete_permissions", path)
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql",
        opts={"as_sql": True, "literal_binds": True, "output_buffer": output},
    )
    with Operations.context(context):
        getattr(revision, direction)()
    return output.getvalue()


def test_delete_permissions_are_seeded_for_admin_only():
    for code in ["qualifications.delete", "organizations.types.delete"]:
        assert code in effective_permissions(set(PERMISSIONS))
        assert code in effective_permissions(ROLE_PERMISSIONS["ADMIN"])
        assert all(
            code not in effective_permissions(codes)
            for role, codes in ROLE_PERMISSIONS.items()
            if role != "ADMIN"
        )


def test_upgrade_is_idempotent_and_only_grants_admin():
    sql = sql_for("upgrade")
    assert "qualifications.delete" in sql and "organizations.types.delete" in sql
    assert sql.count("r.code = 'ADMIN'") == 2
    assert "ON CONFLICT (code) DO NOTHING" in sql
    assert "ON CONFLICT DO NOTHING" in sql
    assert "DELETE FROM" not in sql


def test_downgrade_removes_only_the_two_permissions():
    sql = sql_for("downgrade")
    assert "DELETE FROM role_permissions" in sql and "DELETE FROM permissions" in sql
    assert "qualifications.delete" in sql and "organizations.types.delete" in sql
    assert "DELETE FROM qualifications" not in sql
    assert "DELETE FROM organization_types" not in sql
