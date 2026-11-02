"""Every mounted operation needs a reviewed authentication/permission policy."""

import json
import re
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
from app.modules.events.services import events as event_service
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import get_file_actor
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.permissions.catalog import DEFINITIONS
from app.modules.permissions.services import authorization
from app.shared import PaginationMeta
from tests.support.permission_inventory import inventory

POLICY = json.loads(Path(__file__).with_name("route-policy.json").read_text())
PRIVATE = [row for row in POLICY if row["policy"] != "public-auth-or-reference"]
GUARDED = [row for row in PRIVATE if row["all"] or row["any"]]


def concrete_path(row):
    return re.sub(
        r"\{([^}]+)\}",
        lambda match: "1" if match[1] == "part_number" else str(uuid.uuid4()),
        row["path"],
    )


@pytest.fixture
def client():
    previous = app.dependency_overrides.copy()
    session = AsyncMock()

    async def db():
        yield session

    app.dependency_overrides[get_db] = db
    # No lifespan: this matrix must never start workers or contact providers.
    http = TestClient(app, raise_server_exceptions=True)
    try:
        yield http
    finally:
        http.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def test_every_route_has_an_explicit_reviewed_policy():
    actual = inventory(app.routes)
    expected = [
        {key: value for key, value in row.items() if key != "policy"} for row in POLICY
    ]
    assert actual == expected, (
        "Review and update route-policy.json when adding or changing routes"
    )
    for row in actual:
        for code in row["all"] + [code for group in row["any"] for code in group]:
            assert DEFINITIONS[code]["active"], (row["path"], code)


@pytest.mark.parametrize(
    "row", PRIVATE, ids=lambda row: f"{row['method']} {row['path']}"
)
def test_every_private_route_rejects_anonymous_requests(client, row):
    response = client.request(row["method"], concrete_path(row), json={})
    assert response.status_code == 401, response.text


@pytest.mark.parametrize(
    "row", GUARDED, ids=lambda row: f"{row['method']} {row['path']}"
)
def test_every_declared_permission_route_denies_an_empty_grant_set(
    client, monkeypatch, row
):
    user_id = uuid.uuid4()
    app.dependency_overrides[authorization.get_current_user] = lambda: SimpleNamespace(
        id=user_id
    )
    app.dependency_overrides[get_actor] = lambda: WorkflowActor(
        user_id, frozenset(), frozenset(), True
    )
    app.dependency_overrides[get_file_actor] = lambda: FileActor(user_id, frozenset())
    monkeypatch.setattr(authorization, "has_permission", AsyncMock(return_value=False))
    response = client.request(row["method"], concrete_path(row), json={})
    assert response.status_code == 403, response.text


def test_event_opportunities_accepts_permission_without_volunteer_role(
    client, monkeypatch
):
    user_id = uuid.uuid4()
    app.dependency_overrides[authorization.get_current_user] = lambda: SimpleNamespace(
        id=user_id
    )
    app.dependency_overrides[get_actor] = lambda: WorkflowActor(
        user_id, frozenset({"activities.read"}), frozenset(), True
    )
    monkeypatch.setattr(authorization, "has_permission", AsyncMock(return_value=True))
    monkeypatch.setattr(
        event_service,
        "list_volunteer_opportunities",
        AsyncMock(
            return_value=(
                [],
                PaginationMeta(
                    page=1,
                    page_size=12,
                    total_items=0,
                    total_pages=0,
                    has_next=False,
                    has_previous=False,
                ),
            )
        ),
    )

    response = client.get(
        "/api/v1/events/opportunities?page=1&page_size=12&audience=ALL"
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"] == []


@pytest.mark.parametrize("missing", ["roles.create", "permissions.update"])
def test_role_creation_cannot_assign_grants_without_both_rights(
    client, monkeypatch, missing
):
    app.dependency_overrides[authorization.get_current_user] = lambda: SimpleNamespace(
        id=uuid.uuid4()
    )

    async def allowed(_db, _user_id, code):
        return code != missing

    monkeypatch.setattr(authorization, "has_permission", allowed)
    response = client.post(
        "/api/v1/roles",
        json={"name": "Reviewer", "permission_ids": [str(uuid.uuid4())]},
    )
    assert response.status_code == 403
    assert missing in response.json()["detail"]
