"""Real PostgreSQL/API tests; each test rolls back an outer transaction."""

import os
from datetime import UTC, datetime
from functools import lru_cache

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token, hash_password
from app.modules.locations.models import (
    Location,
    LocationType,
    LocationTypeParentRule,
)
from app.modules.permissions.catalog import DEFINITIONS, RETIRED_CODES
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserStatus
from app.seeders.seed_bhutan_locations import TYPE_DEFINITIONS

TEST_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not TEST_URL,
        reason="Set TEST_DATABASE_URL to a migrated disposable PostgreSQL database",
    ),
]

LOCATION_PERMISSIONS = [
    code
    for code in DEFINITIONS
    if code.startswith("locations.") and code not in RETIRED_CODES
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
            grouped = {
                row.code: row
                for row in await session.scalars(
                    select(Permission).where(
                        Permission.code.in_({"catalogs.view", "catalogs.administer"})
                    )
                )
            }
            permissions = {
                code: grouped[
                    "catalogs.view"
                    if code == "locations.read"
                    else "catalogs.administer"
                ]
                for code in LOCATION_PERMISSIONS
            }
            role = Role(
                code="TEST_LOCATION_MANAGER",
                name="Test location manager",
                is_system_role=False,
            )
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
            for p in grouped.values():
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


async def clear_locations(api):
    """Empty the seeded hierarchy so a test can build its own; rolled back later."""
    await api[1].execute(delete(Location))
    await api[1].execute(delete(LocationTypeParentRule))
    await api[1].execute(delete(LocationType))
    await api[1].commit()


async def location_type(api, code, **kwargs):
    [definition] = [row for row in TYPE_DEFINITIONS if row["code"] == code]
    return await request_ok(api, "POST", ADMIN + "/types", definition | kwargs, 201)


async def parent_rule(api, parent, child):
    return await request_ok(
        api,
        "POST",
        ADMIN + "/parent-rules",
        {"parent_type_id": parent["id"], "child_type_id": child["id"]},
        201,
    )


async def area(api, type_id, name, parent_id=None, **kwargs):
    return await request_ok(
        api,
        "POST",
        ADMIN,
        {"location_type_id": type_id, "name": name, "parent_id": parent_id, **kwargs},
        201,
    )


async def graph(api):
    await clear_locations(api)
    root_type = await location_type(api, "DZONGKHAG")
    child_type = await location_type(api, "GEWOG")
    leaf_type = await location_type(api, "CHIWOG")
    await parent_rule(api, root_type, child_type)
    await parent_rule(api, child_type, leaf_type)
    root = await area(api, root_type["id"], "Test Root")
    child = await area(api, child_type["id"], "Test Child", root["id"])
    leaf = await area(api, leaf_type["id"], "Test Village", child["id"])
    return root_type, child_type, leaf_type, root, child, leaf
