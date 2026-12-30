"""Each declared permission is necessary and sufficient to pass its route check.

Checks are set membership, so refusing an account that holds every other permission
also proves that no single wrong permission, or mix of them, opens the operation.
"""

import json
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import get_file_actor
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.permissions.catalog import (
    DEFINITIONS,
    GROUP_OPERATIONS,
    RETIRED_CODES,
)
from app.modules.permissions.services import authorization
from tests.support.permission_inventory import concrete_path

POLICY = json.loads(Path(__file__).with_name("route-policy.json").read_text())
GUARDED = [row for row in POLICY if row["all"] or row["any"]]
OPERATIONS = frozenset(DEFINITIONS) - RETIRED_CODES
# The stub endpoint answers 418. A 422 means the body failed after the access check.
PASSED = {418, 422}


@pytest.fixture(scope="module")
def request_with():
    patch = pytest.MonkeyPatch()
    user_id = uuid.uuid4()
    granted: set[str] = set()

    session = AsyncMock()
    session.get.return_value = None

    async def db():
        yield session

    async def has_permission(_session, _user_id, code):
        return code in granted

    async def endpoint(**_):
        raise HTTPException(418)

    previous = app.dependency_overrides.copy()
    app.dependency_overrides |= {
        get_db: db,
        authorization.get_current_user: lambda: SimpleNamespace(id=user_id),
        get_actor: lambda: WorkflowActor(
            user_id, frozenset(granted), frozenset(), True
        ),
        get_file_actor: lambda: FileActor(user_id, frozenset(granted)),
    }
    patch.setattr(authorization, "has_permission", has_permission)
    patch.setattr("fastapi.routing.run_endpoint_function", endpoint)
    # No lifespan: this matrix must never start workers or contact providers.
    http = TestClient(app)

    def request(row, codes):
        granted.clear()
        granted.update(codes)
        return http.request(row["method"], concrete_path(row), json={}).status_code

    try:
        yield request
    finally:
        http.close()
        patch.undo()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


@pytest.mark.parametrize(
    "row", GUARDED, ids=lambda row: f"{row['method']} {row['path']}"
)
def test_only_the_declared_permission_opens_the_operation(request_with, row):
    for code in row["all"]:
        assert request_with(row, OPERATIONS - {code}) == 403, f"without {code}"
    for choices in row["any"]:
        assert request_with(row, OPERATIONS - set(choices)) == 403, (
            f"without any of {choices}"
        )
        for code in choices:
            others = [group[0] for group in row["any"] if group is not choices]
            assert request_with(row, {*row["all"], *others, code}) in PASSED, code
    needed = {*row["all"], *(group[0] for group in row["any"])}
    assert request_with(row, needed) in PASSED


# Operations that one permission starts but cannot finish. Remove an entry once fixed.
NEEDS_ANOTHER_PERMISSION = {
    # F1: editing an account also asks for the right to assign roles, and vice versa.
    "accounts.manage": {"POST /api/v1/users", "PUT /api/v1/users/{user_id}"},
    "access.assign": {"POST /api/v1/users", "PUT /api/v1/users/{user_id}"},
    "events.organize": {
        "POST /api/v1/events/{event_id}/certificate-requests/issue",
    },
    "certificates.issue_events": {
        "POST /api/v1/events/{event_id}/certificate-requests/issue",
    },
    "audit.view": {"GET /api/v1/admin/audit-logs/export"},
    "audit_logs.export": {"GET /api/v1/admin/audit-logs/export"},
}


def test_permissions_that_depend_on_another_permission_are_known():
    actual: dict[str, set[str]] = {}
    for code, operations in GROUP_OPERATIONS.items():
        for row in GUARDED:
            needed = set(row["all"])
            if needed & operations and not needed <= operations:
                actual.setdefault(code, set()).add(f"{row['method']} {row['path']}")
    assert actual == NEEDS_ANOTHER_PERMISSION


def test_client_checks_screens_against_the_current_permissions():
    fixture = (
        Path(__file__).resolve().parents[4]
        / "client/tests/fixtures/permission-operations.json"
    )
    assert json.loads(fixture.read_text()) == {
        code: sorted(operations) for code, operations in GROUP_OPERATIONS.items()
    }, "Run: python -m tests.support.permission_inventory --write-client-fixture"
