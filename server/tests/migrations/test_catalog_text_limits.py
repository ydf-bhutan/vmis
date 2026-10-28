"""Compile the revision using PostgreSQL offline operations; never connect to a DB."""

import importlib.util
from io import StringIO
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations


def revision_sql(direction):
    path = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/20261028_0047_catalog_text_limits.py"
    )
    spec = importlib.util.spec_from_file_location("catalog_text_limits", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": output}
    )
    with Operations.context(context):
        getattr(migration, direction)()
    return output.getvalue()


def test_upgrade_widens_columns_and_keeps_content():
    sql = revision_sql("upgrade")
    assert "ALTER TABLE event_types ALTER COLUMN name TYPE VARCHAR(255)" in sql
    assert "ALTER TABLE locations ALTER COLUMN local_name TYPE VARCHAR(255)" in sql
    assert (
        "ADD CONSTRAINT ck_gnh_pillars_description CHECK (description IS NULL OR length(description) <= 10000)"
        in sql
    )
    assert "ADD CONSTRAINT ck_qualifications_description" in sql
    assert sql.index("RAISE EXCEPTION") < sql.index("ALTER TABLE")
    assert (
        "UPDATE " not in sql and "DELETE FROM" not in sql and "DROP COLUMN" not in sql
    )


def test_downgrade_refuses_data_that_would_be_truncated_before_any_ddl():
    sql = revision_sql("downgrade")
    assert "length(name) > 100" in sql
    assert "length(description) > 1500" in sql
    assert sql.rindex("RAISE EXCEPTION") < sql.index("ALTER TABLE")
    assert "ALTER TABLE event_types ALTER COLUMN name TYPE VARCHAR(100)" in sql
    assert "UPDATE " not in sql and "DELETE FROM" not in sql
