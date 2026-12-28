"""Standalone commands and Alembic must register every domain model."""

import subprocess
import sys
from pathlib import Path


def test_central_registry_covers_all_domain_models_in_a_fresh_process():
    script = """
from importlib import import_module
from pathlib import Path
from sqlalchemy.orm import configure_mappers
from app.db.base import Base
from app.db.models import register_models
register_models()
registered = set(Base.metadata.tables)
for path in Path('app/modules').glob('*/models/__init__.py'):
    import_module(f'app.modules.{path.parent.parent.name}.models')
configure_mappers()
missing = set(Base.metadata.tables) - registered
assert not missing, f'Unregistered domain tables: {sorted(missing)}'
assert {'testimonials', 'testimonial_status_events', 'resources', 'notification_messages'} <= registered
for table in Base.metadata.tables.values():
    for foreign_key in table.foreign_keys:
        assert foreign_key.column.table.name in registered
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parents[3],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
