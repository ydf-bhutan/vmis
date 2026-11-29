"""Verify the organization deletion grant without touching application data."""

import importlib.util
from io import StringIO
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.modules.permissions.catalog import effective_permissions
from app.seeders.seed_rbac import PERMISSIONS, ROLE_PERMISSIONS


def test_delete_permission_is_not_granted_to_non_admin_roles():
    assert "organizations.delete" in effective_permissions(set(PERMISSIONS))
    assert "organizations.delete" in effective_permissions(ROLE_PERMISSIONS["ADMIN"])
    assert all(
        "organizations.delete" not in effective_permissions(codes)
        for role, codes in ROLE_PERMISSIONS.items()
        if role != "ADMIN"
    )
    assert all(
        "organizations.archive" not in effective_permissions(codes)
        for codes in ROLE_PERMISSIONS.values()
    )


def test_permission_migration_is_idempotent_and_retires_archive():
    path = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/20261116_0097_organization_delete_permission.py"
    )
    spec = importlib.util.spec_from_file_location(
        "organization_delete_permission", path
    )
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql",
        opts={"as_sql": True, "literal_binds": True, "output_buffer": output},
    )
    with Operations.context(context):
        revision.upgrade()
    sql = output.getvalue()
    assert "organizations.delete" in sql
    assert "r.code = 'ADMIN'" in sql
    assert "ON CONFLICT (code) DO NOTHING" in sql
    assert "ON CONFLICT DO NOTHING" in sql
    assert "is_active = false" in sql and "organizations.archive" in sql
    assert "DELETE FROM organizations" not in sql
