import importlib.util
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

from sqlalchemy.dialects.postgresql import asyncpg
from sqlalchemy.sql.elements import TextClause


def test_sdg_seed_ids_are_bound_as_postgres_uuids(monkeypatch) -> None:
    migration_path = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "20261008_0012_sdgs.py"
    )
    spec = importlib.util.spec_from_file_location("sdg_migration", migration_path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    operations = MagicMock()
    monkeypatch.setattr(migration, "op", operations)
    monkeypatch.setattr(migration, "has_canonical_table", lambda *_: False)

    migration.upgrade()

    seed_statements = [
        call.args[0]
        for call in operations.execute.call_args_list
        if isinstance(call.args[0], TextClause)
        and "INSERT INTO sdgs" in call.args[0].text
    ]
    assert len(seed_statements) == 6
    for statement in seed_statements:
        compiled = statement.compile(dialect=asyncpg.dialect())
        assert "$1::UUID" in str(compiled)
        assert isinstance(compiled.params["id"], UUID)
