"""Real PostgreSQL/API tests; each test rolls back an outer transaction."""

import os
from datetime import UTC, datetime
from functools import lru_cache

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token, hash_password
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserStatus
from app.seeders.location_permissions import LOCATION_PERMISSIONS

TEST_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not TEST_URL,
        reason="Set TEST_DATABASE_URL to a migrated disposable PostgreSQL database",
    ),
]

PUBLIC = "/api/v1/locations"

ADMIN = "/api/v1/admin/locations"


@lru_cache
def password_hash():
    return hash_password("location-test-password-123")


@pytest_asyncio.fixture
async def api():
    assert TEST_URL
    database_name = make_url(TEST_URL).database or ""
    assert "validation" in database_name or "test" in database_name, (
        "Only use a disposable test database"
    )
    engine = create_async_engine(TEST_URL)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            permissions = {}
            for code, (name, description) in LOCATION_PERMISSIONS.items():
                permission = await session.scalar(
                    select(Permission).where(Permission.code == code)
                )
                if permission is None:
                    permission = Permission(
                        code=code,
                        name=name,
                        description=description,
                        module="locations",
                    )
                    session.add(permission)
                    await session.flush()
                permissions[code] = permission
            role = Role(code="TEST_LOCATION_MANAGER", name="Test location manager")
            admin = User(
                email="location-admin@example.com",
                email_verified_at=datetime.now(UTC),
                username="location-admin",
                password_hash=password_hash(),
                status=UserStatus.ACTIVE,
            )
            ordinary = User(
                email="location-user@example.com",
                email_verified_at=datetime.now(UTC),
                username="location-user",
                password_hash=password_hash(),
                status=UserStatus.ACTIVE,
            )
            session.add_all([role, admin, ordinary])
            await session.flush()
            session.add(UserRole(user_id=admin.id, role_id=role.id))
            for p in permissions.values():
                session.add(RolePermission(role_id=role.id, permission_id=p.id))
            await session.commit()

            async def database():
                yield session

            app.dependency_overrides[get_db] = database
            headers = {
                "Authorization": "Bearer "
                + create_access_token(admin.id, get_settings())
            }
            ordinary_headers = {
                "Authorization": "Bearer "
                + create_access_token(ordinary.id, get_settings())
            }
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver"
            ) as client:
                yield client, session, headers, ordinary_headers, permissions
            app.dependency_overrides.clear()
        await transaction.rollback()
    await engine.dispose()


async def request_ok(api, method, url, body=None, status=200, *, auth=True):
    response = await api[0].request(
        method, url, json=body, headers=api[2] if auth else {}
    )
    assert response.status_code == status, response.text
    assert response.json()["success"] is True
    return response.json()["data"]


async def country(api, iso2="ZZ", iso3="ZZZ", **kwargs):
    return await request_ok(
        api,
        "POST",
        ADMIN + "/countries",
        {"iso2": iso2, "iso3": iso3, "name": "Test Country", **kwargs},
        201,
    )


async def location_type(api, country_id, code, level, **kwargs):
    return await request_ok(
        api,
        "POST",
        ADMIN + "/types",
        {
            "country_id": country_id,
            "code": code,
            "name": code.title(),
            "category": "ADMINISTRATIVE",
            "level_order": level,
            **kwargs,
        },
        201,
    )


async def area(api, country_id, type_id, name, parent_id=None, **kwargs):
    return await request_ok(
        api,
        "POST",
        ADMIN,
        {
            "country_id": country_id,
            "location_type_id": type_id,
            "name": name,
            "parent_id": parent_id,
            **kwargs,
        },
        201,
    )


async def graph(api):
    c = await country(api)
    root_type = await location_type(api, c["id"], "REGION", 10)
    child_type = await location_type(api, c["id"], "DISTRICT", 20)
    leaf_type = await location_type(api, c["id"], "LOCALITY", 30)
    for p, ch in [(root_type, child_type), (child_type, leaf_type)]:
        await request_ok(
            api,
            "POST",
            ADMIN + "/parent-rules",
            {"parent_type_id": p["id"], "child_type_id": ch["id"]},
            201,
        )
    root = await area(api, c["id"], root_type["id"], "Test Root")
    child = await area(api, c["id"], child_type["id"], "Test Child", root["id"])
    leaf = await area(api, c["id"], leaf_type["id"], "Test Village", child["id"])
    return c, root_type, child_type, leaf_type, root, child, leaf
