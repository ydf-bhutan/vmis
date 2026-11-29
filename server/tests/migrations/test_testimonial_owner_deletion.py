"""Retained testimonial deletion grants and downgrade preflight."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest

from app.modules.permissions.catalog import effective_permissions
from app.seeders.seed_rbac import ROLE_PERMISSIONS


def test_delete_own_defaults_for_participants_and_admin():
    for role in ("ADMIN", "USER", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"):
        assert "testimonials.delete_own" in effective_permissions(
            ROLE_PERMISSIONS[role]
        )
    assert "APPLICANT" not in ROLE_PERMISSIONS


def test_downgrade_cannot_remove_retained_deletion_metadata(monkeypatch):
    path = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/20261106_0086_testimonial_owner_deletion.py"
    )
    spec = importlib.util.spec_from_file_location("testimonial_owner_deletion", path)
    assert spec is not None and spec.loader is not None
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    connection = Mock()
    connection.scalar.return_value = True
    execute = Mock()
    drop = Mock()
    monkeypatch.setattr(revision.op, "get_bind", lambda: connection)
    monkeypatch.setattr(revision.op, "execute", execute)
    monkeypatch.setattr(revision.op, "drop_column", drop)
    with pytest.raises(RuntimeError, match="retained testimonial deletion metadata"):
        revision.downgrade()
    execute.assert_not_called()
    drop.assert_not_called()
