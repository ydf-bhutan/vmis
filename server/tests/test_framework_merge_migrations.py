import importlib.util
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.db import migration_compat

SERVER = Path(__file__).resolve().parents[1]


def load_migration(filename):
    spec = importlib.util.spec_from_file_location(
        "framework_migration", SERVER / "alembic" / "versions" / filename
    )
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_migration_graph_has_one_head_and_retains_both_histories():
    scripts = ScriptDirectory.from_config(Config(str(SERVER / "alembic.ini")))
    assert scripts.get_heads() == ["20261012_0028"]
    revisions = {revision.revision for revision in scripts.walk_revisions()}
    assert {"20261008_0013", "20261012_0027", "009388742d96"} <= revisions


@pytest.mark.parametrize(
    "filename",
    [
        "009388742d96_add_audit_logs.py",
        "b15018fd6d5a_add_focus_areas.py",
        "17403c45120b_add_gnh_pillars.py",
        "20261008_0012_sdgs.py",
    ],
)
def test_older_migrations_leave_canonical_tables_untouched(monkeypatch, filename):
    migration = load_migration(filename)
    operations = MagicMock()
    monkeypatch.setattr(migration, "op", operations)
    monkeypatch.setattr(migration, "has_canonical_table", lambda *_: True)
    migration.upgrade()
    migration.downgrade()
    operations.create_table.assert_not_called()
    operations.drop_table.assert_not_called()
    operations.execute.assert_not_called()


def test_archiving_releases_primary_unique_and_secondary_index_names(monkeypatch):
    from sqlalchemy.dialects.postgresql import dialect

    connection = MagicMock()
    connection.dialect = dialect()
    inspector = MagicMock()
    inspector.has_table.side_effect = lambda name: name == "sdgs"
    inspector.get_columns.return_value = [{"name": "number"}]
    inspector.get_pk_constraint.return_value = {"name": "sdgs_pkey"}
    inspector.get_unique_constraints.return_value = [{"name": "uq_sdgs_number"}]
    inspector.get_indexes.return_value = [
        {"name": "uq_sdgs_number"},
        {"name": "uq_sdgs_name_lower"},
    ]
    monkeypatch.setattr(migration_compat.sa, "inspect", lambda _: inspector)
    migration_compat.archive_conflicting_table(connection, "sdgs", "goal_number")
    statements = [str(call.args[0]) for call in connection.execute.call_args_list]
    assert statements == [
        "ALTER TABLE sdgs RENAME TO legacy_sdgs",
        "ALTER INDEX sdgs_pkey RENAME TO legacy_sdgs_pkey",
        "ALTER INDEX uq_sdgs_name_lower RENAME TO legacy_uq_sdgs_name_lower",
        "ALTER INDEX uq_sdgs_number RENAME TO legacy_uq_sdgs_number",
    ]


def test_archiving_refuses_to_overwrite_existing_archive(monkeypatch):
    connection = MagicMock()
    inspector = MagicMock()
    inspector.has_table.return_value = True
    inspector.get_columns.return_value = [{"name": "number"}]
    monkeypatch.setattr(migration_compat.sa, "inspect", lambda _: inspector)
    with pytest.raises(RuntimeError, match="legacy_sdgs already exists"):
        migration_compat.archive_conflicting_table(connection, "sdgs", "goal_number")
    connection.execute.assert_not_called()
