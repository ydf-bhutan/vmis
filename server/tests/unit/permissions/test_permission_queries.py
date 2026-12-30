"""Permission lookups retain active-role, expiry, and catalog ordering filters."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from app.modules.permissions.repositories import catalog, permissions
from app.shared import PaginationParams


@pytest.mark.asyncio
async def test_effective_permission_query_filters_inactive_and_expired_grants():
    db = AsyncMock()
    db.execute.return_value = [("events.withdraw", True)]

    codes = await permissions.get_user_permission_codes(db, uuid.uuid4())

    assert codes == {"events.withdraw", "events.read", "events.cancel", "events.delete"}
    sql = str(db.execute.call_args.args[0])
    assert "roles.is_active IS true" in sql
    assert "permissions.is_active IS true" in sql
    assert "user_roles.expires_at IS NULL" in sql
    assert "user_roles.expires_at >" in sql
    assert "DISTINCT" in sql


@pytest.mark.asyncio
async def test_pending_coordinator_grants_only_allowlisted_read_operations():
    db = AsyncMock()
    db.execute.return_value = [
        ("vimo.use", True),
        ("events.run", False),
        ("consent.review_scoped", False),
        ("organizations.manage_assigned", False),
        ("reports.view", False),
        ("assistant.shortlisting.use", False),
    ]
    assert await permissions.get_user_permission_codes(db, uuid.uuid4()) == {
        "vimo.use",
        "assistant.guidance.use",
        "assistant.personal.use",
        "assistant.actions.use",
        "events.read",
        "volunteers.consents.read_scoped",
        "organizations.memberships.read_scoped",
        "organizations.read_scoped",
    }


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
