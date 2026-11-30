"""Report role reconciliation uses the existing runtime permission group."""

import importlib.util
from io import StringIO
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations


def upgrade_sql() -> str:
    path = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/20261130_0136_reconcile_report_group_grants.py"
    )
    spec = importlib.util.spec_from_file_location("report_group_grants", path)
    assert spec and spec.loader
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql",
        opts={"as_sql": True, "literal_binds": True, "output_buffer": output},
    )
    with Operations.context(context):
        revision.upgrade()
    return output.getvalue()


def test_report_grants_use_existing_group_for_all_reporting_roles():
    sql = upgrade_sql()
    assert "reports.view" in sql
    assert "reports.read" not in sql
    for role in ["ADMIN", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"]:
        assert role in sql
    assert "ON CONFLICT DO NOTHING" in sql
