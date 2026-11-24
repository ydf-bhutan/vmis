import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import get_file_actor


@pytest.mark.parametrize(
    "permission", ["events.read", "events.create", "events.update"]
)
def test_event_editors_get_minimal_active_choices_without_catalog_admin_rights(
    permission,
):
    identifier = uuid.uuid4()
    db = AsyncMock()
    db.execute.return_value = SimpleNamespace(
        mappings=lambda: [{"id": identifier, "name": "Active choice"}]
    )

    async def session():
        yield db

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = session
    app.dependency_overrides[get_file_actor] = lambda: FileActor(
        uuid.uuid4(), frozenset({permission})
    )
    client = TestClient(app)
    try:
        response = client.get("/api/v1/events/options")
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert set(data) == {
            "event_types",
            "skills",
            "focus_areas",
            "sdgs",
            "gnh_pillars",
        }
        assert all(
            rows == [
                {"id": str(identifier), "name": "Active choice", "logo_file_id": None}
            ]
            for rows in data.values()
        )
        assert db.execute.await_count == 5
        assert all(
            "is_active IS true" in str(call.args[0]) and "LIMIT" in str(call.args[0])
            for call in db.execute.call_args_list
        )
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
