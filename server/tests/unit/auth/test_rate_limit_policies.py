"""Every route keeps the admission policy its cost requires."""

from types import SimpleNamespace
from typing import get_args
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.core.rate_limit_policies import (
    CURRENT_PASSWORD_ROUTES,
    DEFAULT_ENFORCED,
    POLICIES,
    PUBLIC_SEARCH_PATHS,
    SOURCE_ROUTES,
    PolicyID,
    actor_cost,
)
from app.main import app
from app.modules.users.models import UserStatus
from app.modules.users.services import management
from tests.support.permission_inventory import inventory


def test_every_policy_is_defined_and_enforced_by_default():
    assert set(POLICIES) == set(get_args(PolicyID)) == DEFAULT_ENFORCED


def test_named_routes_exist():
    routes = {(row["method"], row["path"]) for row in inventory(app.routes)}
    assert set(SOURCE_ROUTES) <= routes
    assert {("POST", path) for path in CURRENT_PASSWORD_ROUTES} <= routes
    assert {("GET", path) for path in PUBLIC_SEARCH_PATHS} <= routes


def test_report_rendering_uses_the_export_budget():
    path = "/api/v1/volunteer-shortlists/{identifier}/selection/report"
    assert actor_cost("GET", path) == "export"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("purpose", "status"),
    [("INVITATION", UserStatus.PENDING), ("RECOVERY", UserStatus.ACTIVE)],
)
async def test_account_link_cooldown_blocks_before_sending(
    monkeypatch, purpose, status
):
    user = SimpleNamespace(id=uuid4(), status=status)
    issue = AsyncMock()
    admit = AsyncMock(side_effect=HTTPException(429))
    monkeypatch.setattr(management, "get_managed_user", AsyncMock(return_value=user))
    monkeypatch.setattr(management, "_issue_account_link", issue)
    monkeypatch.setattr(management, "admit_identity", admit)
    request = object()
    with pytest.raises(HTTPException, match="429"):
        await management.send_account_link(AsyncMock(), user.id, purpose, None, request)
    admit.assert_awaited_once_with(request, "account_link", str(user.id))
    issue.assert_not_awaited()
