"""Permission lookups retain active-role, expiry, and catalog ordering filters."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.permissions.repositories import catalog, permissions
from app.shared import PaginationParams


@pytest.mark.asyncio
async def test_effective_permission_query_filters_inactive_and_expired_grants():
    db = AsyncMock()
    db.scalars.return_value = SimpleNamespace(
        all=lambda: ["events.organize"]
    )

    codes = await permissions.get_user_permission_codes(db, uuid.uuid4())

    assert codes == {"events.organize", "events.read", "events.create", "events.update"}
    sql = str(db.scalars.call_args.args[0])
    assert "roles.is_active IS true" in sql
    assert "permissions.is_active IS true" in sql
    assert "user_roles.expires_at IS NULL" in sql
    assert "user_roles.expires_at >" in sql
    assert "DISTINCT" in sql


@pytest.mark.asyncio
@pytest.mark.parametrize("matched,expected", [(True, True), (False, False)])
async def test_active_role_lookup_requires_live_role_and_relation(matched, expected):
    db = AsyncMock()
    db.scalar.return_value = uuid.uuid4() if matched else None
    result = await permissions.user_has_active_role(
        db, uuid.uuid4(), "ADMIN", now=datetime(2026, 10, 23, tzinfo=UTC)
    )
    assert result is expected
    sql = str(db.scalar.call_args.args[0])
    assert "roles.is_active IS true" in sql
    assert "user_roles.expires_at IS NULL" in sql
    assert "user_roles.expires_at >" in sql


@pytest.mark.asyncio
async def test_permission_catalog_has_deterministic_category_and_name_order(
    monkeypatch,
):
    db = AsyncMock()
    pagination = PaginationParams(page=2, page_size=10)
    captured = {}

    async def paginate(session, statement, page):
        captured["sql"] = str(statement)
        assert session is db and page is pagination
        return [], "metadata"

    monkeypatch.setattr(catalog, "paginate_statement", paginate)
    assert await catalog.list_permissions(db, pagination) == ([], "metadata")
    assert "ORDER BY permissions.category, permissions.name" in captured["sql"]
