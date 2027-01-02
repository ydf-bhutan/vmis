import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.users.routers import lookups
from app.modules.users.services import assignable_roles


def role(name, *codes):
    return SimpleNamespace(
        id=uuid.uuid4(),
        name=name,
        is_active=True,
        permissions=[
            SimpleNamespace(permission=SimpleNamespace(code=code)) for code in codes
        ],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("limited", [False, True])
@pytest.mark.parametrize("admin", [False, True])
async def test_role_choices_match_what_the_person_may_assign(
    monkeypatch, limited, admin
):
    rows = [role("User", "profile.read"), role("Stronger", "audit_logs.read")]
    db = AsyncMock()
    db.scalars.return_value = SimpleNamespace(all=lambda: rows)
    for name, value in (
        ("is_limited", limited),
        ("user_has_active_role", admin),
        ("get_user_permission_codes", {"profile.read", "roles.assign"}),
    ):
        monkeypatch.setattr(assignable_roles, name, AsyncMock(return_value=value))
    response = await lookups.assignable_roles(SimpleNamespace(id=uuid.uuid4()), db)
    assert [item.model_dump() for item in response.data] == [
        {"id": rows[0].id, "name": "User", "is_active": True}
    ]
    query = str(db.scalars.call_args.args[0])
    assert "roles.is_active IS true" in query
    assert ("roles.code =" in query) is limited
    assert ("roles.code !=" in query) is not admin
