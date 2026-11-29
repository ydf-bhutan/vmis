"""Withdrawal grants and rollback protections without application data access."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest

from app.modules.permissions.catalog import effective_permissions
from app.seeders.seed_rbac import ROLE_PERMISSIONS


def load_revision():
    path = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/20261106_0085_testimonial_withdrawal.py"
    )
    spec = importlib.util.spec_from_file_location("testimonial_withdrawal", path)
    assert spec is not None and spec.loader is not None
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    return revision


def test_withdrawal_defaults_are_owner_permissions_for_participant_roles():
    for role in ("ADMIN", "USER", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"):
        assert "testimonials.withdraw_own" in effective_permissions(
            ROLE_PERMISSIONS[role]
        )
    assert "APPLICANT" not in ROLE_PERMISSIONS


def test_downgrade_refuses_to_discard_retained_withdrawal_history(monkeypatch):
    revision = load_revision()
    connection = Mock()
    connection.scalar.return_value = True
    constraints = Mock()
    execute = Mock()
    monkeypatch.setattr(revision.op, "get_bind", lambda: connection)
    monkeypatch.setattr(revision, "replace_status_constraints", constraints)
    monkeypatch.setattr(revision.op, "execute", execute)
    with pytest.raises(RuntimeError, match="retained testimonial withdrawal history"):
        revision.downgrade()
    # Preflight checks records and history, before touching constraints or grants.
    query = str(connection.scalar.call_args.args[0])
    assert "testimonial_status_events" in query
    constraints.assert_not_called()
    execute.assert_not_called()
