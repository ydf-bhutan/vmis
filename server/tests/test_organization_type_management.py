import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.organization_types.models import OrganizationType
from app.modules.organization_types.repositories import organization_types as repository
from app.modules.organization_types.schemas import (
    OrganizationTypeCreate,
    OrganizationTypeUpdate,
)
from app.modules.organization_types.services import organization_types as service
from app.modules.users.models import User, UserStatus
from app.shared import PaginationMeta, PaginationParams


@pytest.fixture
def record() -> OrganizationType:
    now = datetime.now(UTC)
    return OrganizationType(
        id=uuid.uuid4(),
        number=7,
        name="Community Organization",
        description="Community groups.",
        is_active=True,
        created_at=now,
        updated_at=now,
    )


@pytest.mark.parametrize("name", ["", "   ", "a" * 121])
def test_invalid_names(name: str) -> None:
    with pytest.raises(ValidationError):
        OrganizationTypeCreate(name=name)


def test_description_limit_and_normalization() -> None:
    with pytest.raises(ValidationError):
        OrganizationTypeCreate(name="School", description="a" * 1501)
    data = OrganizationTypeCreate(name=" School ", description="  ")
    assert data.name == "School"
    assert data.description is None


@pytest.mark.parametrize("field", ["number", "id", "is_active", "descriptionHtml"])
def test_create_rejects_unmanaged_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        OrganizationTypeCreate.model_validate({"name": "School", field: "unexpected"})


@pytest.mark.asyncio
async def test_create_uses_database_number_and_normalizes_fields(monkeypatch) -> None:
    session = AsyncMock()
    captured = []
    session.add = captured.append
    monkeypatch.setattr(
        service, "find_organization_type_by_name", AsyncMock(return_value=None)
    )

    result = await service.create_organization_type(
        session,
        OrganizationTypeCreate(name=" Community Group ", description=" Local group. "),
    )

    assert result is captured[0]
    assert result.name == "Community Group"
    assert result.description == "Local group."
    assert result.is_active is True
    assert "number" not in result.__dict__
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(result)


@pytest.mark.asyncio
async def test_create_rejects_duplicate_without_commit(monkeypatch, record) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        service, "find_organization_type_by_name", AsyncMock(return_value=record)
    )
    with pytest.raises(HTTPException) as error:
        await service.create_organization_type(
            session, OrganizationTypeCreate(name="community organization")
        )
    assert error.value.status_code == 409
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_preserves_number_and_omitted_status(monkeypatch, record) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        service, "find_organization_type", AsyncMock(return_value=record)
    )
    duplicate_lookup = AsyncMock(return_value=None)
    monkeypatch.setattr(service, "find_organization_type_by_name", duplicate_lookup)
    result = await service.update_organization_type(
        session, record.id, OrganizationTypeUpdate(name="Updated Group")
    )
    assert result.number == 7
    assert result.name == "Updated Group"
    assert result.description is None
    assert result.is_active is True
    duplicate_lookup.assert_awaited_once_with(
        session, "Updated Group", exclude_id=record.id
    )


@pytest.mark.asyncio
async def test_update_rejects_duplicate_without_mutating(monkeypatch, record) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        service, "find_organization_type", AsyncMock(return_value=record)
    )
    monkeypatch.setattr(
        service,
        "find_organization_type_by_name",
        AsyncMock(return_value=OrganizationType(id=uuid.uuid4(), name="School")),
    )
    with pytest.raises(HTTPException) as error:
        await service.update_organization_type(
            session, record.id, OrganizationTypeUpdate(name="School")
        )
    assert error.value.status_code == 409
    assert record.name == "Community Organization"
    session.commit.assert_not_awaited()


@pytest.mark.parametrize("operation", ["create", "update", "delete"])
@pytest.mark.asyncio
async def test_integrity_failure_rolls_back(monkeypatch, record, operation) -> None:
    session = AsyncMock()
    session.add = MagicMock()
    session.commit.side_effect = IntegrityError("SQL", {}, Exception("constraint"))
    monkeypatch.setattr(
        service, "find_organization_type", AsyncMock(return_value=record)
    )
    monkeypatch.setattr(
        service, "find_organization_type_by_name", AsyncMock(return_value=None)
    )
    with pytest.raises(HTTPException) as error:
        if operation == "create":
            await service.create_organization_type(
                session, OrganizationTypeCreate(name="New Group")
            )
        elif operation == "update":
            await service.update_organization_type(
                session, record.id, OrganizationTypeUpdate(name="Updated Group")
            )
        else:
            await service.delete_organization_type(session, record.id)
    assert error.value.status_code == 409
    session.rollback.assert_awaited_once()


@pytest.mark.parametrize("operation", ["get", "update", "status", "delete"])
@pytest.mark.asyncio
async def test_missing_records_return_404(monkeypatch, operation) -> None:
    session = AsyncMock()
    type_id = uuid.uuid4()
    monkeypatch.setattr(service, "find_organization_type", AsyncMock(return_value=None))
    with pytest.raises(HTTPException) as error:
        if operation == "get":
            await service.get_organization_type(session, type_id)
        elif operation == "update":
            await service.update_organization_type(
                session, type_id, OrganizationTypeUpdate(name="Missing")
            )
        elif operation == "status":
            await service.set_organization_type_status(session, type_id, False)
        else:
            await service.delete_organization_type(session, type_id)
    assert error.value.status_code == 404
    session.commit.assert_not_awaited()


@pytest.mark.parametrize("is_active", [True, False])
@pytest.mark.asyncio
async def test_status_can_be_changed(monkeypatch, record, is_active) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        service, "find_organization_type", AsyncMock(return_value=record)
    )
    result = await service.set_organization_type_status(session, record.id, is_active)
    assert result.is_active is is_active
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_unused_record(monkeypatch, record) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        service, "find_organization_type", AsyncMock(return_value=record)
    )
    await service.delete_organization_type(session, record.id)
    session.delete.assert_awaited_once_with(record)
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_name_lookup_is_case_insensitive_and_excludes_current_record() -> None:
    session = AsyncMock()
    type_id = uuid.uuid4()
    await repository.find_organization_type_by_name(session, "School", type_id)
    statement = session.scalar.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert "lower(organization_types.name)" in str(compiled)
    assert "organization_types.id !=" in str(compiled)
    assert "school" in compiled.params.values()
    assert type_id in compiled.params.values()


@pytest.mark.asyncio
async def test_list_filters_sorting_and_pagination(monkeypatch) -> None:
    session = AsyncMock()
    pagination = PaginationParams(page=2, page_size=10)
    paginate = AsyncMock(return_value=([], None))
    monkeypatch.setattr(repository, "paginate_statement", paginate)
    await repository.list_organization_types(
        session, pagination, " School ", False, "name", "desc"
    )
    _, statement, params = paginate.await_args.args
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "organization_types.is_active IS false" in sql
    assert "organization_types.name DESC" in sql
    assert "%School%" in compiled.params.values()
    assert params is pagination


@pytest.fixture
def api_client():
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
    )
    user = User(
        id=uuid.uuid4(),
        email="user@example.com",
        username="user",
        password_hash="unused",
        status=UserStatus.ACTIVE,
    )
    session = AsyncMock()
    session.get.return_value = user
    grants = MagicMock()
    grants.all.return_value = []
    session.scalars.return_value = grants

    async def fake_db():
        yield session

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_settings] = lambda: settings
    headers = {"Authorization": f"Bearer {create_access_token(user.id, settings)}"}
    try:
        with TestClient(app) as client:
            yield client, headers, grants
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("method", "path", "body", "permission", "service_name", "expected_status"),
    [
        ("GET", "", None, "read", "get_organization_types", 200),
        ("GET", "/{id}", None, "read", "get_organization_type", 200),
        ("POST", "", {"name": "New Group"}, "create", "create_organization_type", 201),
        (
            "PUT",
            "/{id}",
            {"name": "Updated Group"},
            "update",
            "update_organization_type",
            200,
        ),
        (
            "PATCH",
            "/{id}/status",
            {"is_active": False},
            "deactivate",
            "set_organization_type_status",
            200,
        ),
        ("DELETE", "/{id}", None, "delete", "delete_organization_type", 200),
    ],
)
def test_routes_enforce_specific_permissions_and_return_responses(
    api_client,
    monkeypatch,
    record,
    method,
    path,
    body,
    permission,
    service_name,
    expected_status,
) -> None:
    client, headers, grants = api_client
    url = "/api/v1/organization-types" + path.format(id=record.id)
    result = record
    if service_name == "get_organization_types":
        result = (
            [record],
            PaginationMeta(
                page=1,
                page_size=20,
                total_items=1,
                total_pages=1,
                has_next=False,
                has_previous=False,
            ),
        )
    elif service_name == "delete_organization_type":
        result = None
    handler = AsyncMock(return_value=result)
    monkeypatch.setattr(
        f"app.modules.organization_types.routers.organization_types.{service_name}",
        handler,
    )
    assert client.request(method, url, json=body).status_code == 401
    assert client.request(method, url, json=body, headers=headers).status_code == 403
    grants.all.return_value = ["sdgs.read"]
    assert client.request(method, url, json=body, headers=headers).status_code == 403
    handler.assert_not_awaited()

    grants.all.return_value = [f"organization_types.{permission}"]
    response = client.request(method, url, json=body, headers=headers)
    assert response.status_code == expected_status
    assert response.json()["success"] is True
    data = response.json()["data"]
    if method == "DELETE":
        assert data is None
    elif service_name == "get_organization_types":
        assert data[0]["id"] == str(record.id)
        assert response.json()["meta"]["total_items"] == 1
    else:
        assert data["id"] == str(record.id)
        assert data["number"] == 7
    handler.assert_awaited_once()


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "", {"name": " "}),
        ("POST", "", {"name": "Valid", "number": 1}),
        (
            "PUT",
            "/00000000-0000-0000-0000-000000000000",
            {"description": "Missing name"},
        ),
        ("PATCH", "/00000000-0000-0000-0000-000000000000/status", {}),
        ("GET", "/not-a-uuid", None),
        ("GET", "?page=0", None),
        ("GET", "?page_size=101", None),
        ("GET", "?sort_by=invalid", None),
    ],
)
def test_invalid_requests_return_422(api_client, method, path, body) -> None:
    client, headers, grants = api_client
    grants.all.return_value = [
        f"organization_types.{action}"
        for action in ("read", "create", "update", "deactivate", "delete")
    ]
    response = client.request(
        method, "/api/v1/organization-types" + path, json=body, headers=headers
    )
    assert response.status_code == 422
