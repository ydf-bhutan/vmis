"""Real catalog DELETE routes with synthetic actors and persistence; no database."""

import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.organizations.models import Organization, OrganizationType
from app.modules.organizations.routers.admin import router as organizations
from app.modules.organizations.services import organizations as organization_service
from app.modules.qualifications.models import Qualification
from app.modules.qualifications.routers.qualifications import router as qualifications
from app.modules.qualifications.services import qualifications as qualification_service


def catalog_database():
    db = AsyncMock()
    db.add = Mock()
    # Audit snapshots read synchronous result rows for the actor and target.
    db.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    db.scalars.return_value = []
    return db


@pytest.mark.parametrize(
    "base,permission,module,model",
    [
        (
            "/api/v1/admin/qualifications",
            "qualifications.delete",
            qualification_service,
            Qualification,
        ),
        (
            "/api/v1/admin/organization-types",
            "organizations.types.delete",
            organization_service,
            OrganizationType,
        ),
        (
            "/api/v1/admin/organizations",
            "organizations.delete",
            organization_service,
            Organization,
        ),
    ],
)
def test_catalog_delete_http_contract(base, permission, module, model, monkeypatch):
    app = FastAPI()
    app.include_router(qualifications)
    app.include_router(organizations)
    db = catalog_database()
    row = model(id=uuid.uuid4(), name="Unused entry")
    monkeypatch.setattr(module.repo, "get", AsyncMock(return_value=row))

    async def session():
        yield db

    app.dependency_overrides[get_db] = session
    path = f"{base}/{row.id}"
    with TestClient(app) as client:
        assert client.delete(path).status_code == 401
        app.dependency_overrides[get_actor] = lambda: WorkflowActor(
            uuid.uuid4(), frozenset(), frozenset(), False
        )
        assert client.delete(path).status_code == 403
        db.delete.assert_not_awaited()
        app.dependency_overrides[get_actor] = lambda: WorkflowActor(
            uuid.uuid4(), frozenset({permission}), frozenset(), False
        )
        response = client.delete(path)
        assert response.status_code == 200
        assert response.json()["data"] is None
        db.delete.assert_awaited_once_with(row)


def test_organization_delete_conflict_preserves_record_and_returns_409(monkeypatch):
    app = FastAPI()
    app.include_router(organizations)
    db = catalog_database()
    row = Organization(id=uuid.uuid4(), name="Referenced institution")
    monkeypatch.setattr(organization_service.repo, "get", AsyncMock(return_value=row))
    original = Exception("synthetic foreign-key conflict")
    original.sqlstate = "23503"
    db.flush.side_effect = IntegrityError("DELETE", {}, original)

    async def session():
        yield db

    app.dependency_overrides[get_db] = session
    app.dependency_overrides[get_actor] = lambda: WorkflowActor(
        uuid.uuid4(), frozenset({"organizations.delete"}), frozenset(), False
    )
    with TestClient(app) as client:
        response = client.delete(f"/api/v1/admin/organizations/{row.id}")
        assert response.status_code == 409
        assert "related records" in response.json()["detail"]
        assert (
            client.post(f"/api/v1/admin/organizations/{row.id}/archive").status_code
            == 404
        )
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()
