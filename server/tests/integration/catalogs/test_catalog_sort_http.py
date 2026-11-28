"""New sort parameters are validated and forwarded without database access."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.modules.locations.routers import admin as locations
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.qualifications.routers import qualifications


@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_sort_query_validation_and_forwarding(monkeypatch, direction):
    app = FastAPI()
    app.include_router(qualifications.router)
    app.include_router(locations.router)
    meta = {
        "page": 2,
        "page_size": 10,
        "total_items": 0,
        "total_pages": 0,
        "has_next": False,
        "has_previous": True,
    }
    qualification_query = AsyncMock(return_value=([], meta))
    type_query = AsyncMock(return_value=([], meta))
    monkeypatch.setattr(qualifications, "list_qualifications", qualification_query)
    monkeypatch.setattr(locations.types, "list_filtered", type_query)

    async def db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = db
    app.dependency_overrides[get_actor] = lambda: WorkflowActor(
        uuid.uuid4(), frozenset({"qualifications.read"}), frozenset(), False
    )
    app.dependency_overrides[locations.read_access] = lambda: SimpleNamespace(
        id=uuid.uuid4()
    )
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/admin/qualifications",
            params={
                "page": 2,
                "page_size": 10,
                "search": "example",
                "is_active": False,
                "sort_order": direction,
            },
        )
        assert response.status_code == 200
        assert qualification_query.call_args.args[1].page == 2
        assert qualification_query.call_args.args[2:] == ("example", False, direction)
        sort = "name" if direction == "asc" else "-name"
        response = client.get(
            "/api/v1/admin/locations/types",
            params={"page": 2, "page_size": 10, "sort": sort},
        )
        assert response.status_code == 200
        assert type_query.call_args.kwargs["sort"] == sort
        assert type_query.call_args.args[1].page == 2
        qualification_query.reset_mock()
        type_query.reset_mock()
        assert (
            client.get(
                "/api/v1/admin/qualifications", params={"sort_order": "unexpected"}
            ).status_code
            == 422
        )
        assert (
            client.get(
                "/api/v1/admin/locations/types", params={"sort": "unexpected"}
            ).status_code
            == 422
        )
        qualification_query.assert_not_awaited()
        type_query.assert_not_awaited()
