import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.users.routers import lookups


@pytest.mark.asyncio
@pytest.mark.parametrize("scope", [None, [uuid.uuid4()]])
async def test_role_assignment_lookup_does_not_require_role_catalog_administration(
    monkeypatch, scope
):
    actor = SimpleNamespace(id=uuid.uuid4())
    identifier = uuid.uuid4()
    db = AsyncMock()
    db.scalars.return_value = SimpleNamespace(
        all=lambda: [SimpleNamespace(id=identifier, name="Volunteer", is_active=True)]
    )
    monkeypatch.setattr(lookups, "area_ids", AsyncMock(return_value=scope))
    response = await lookups.assignable_roles(actor, db)
    assert response.data[0].model_dump() == {
        "id": identifier,
        "name": "Volunteer",
        "is_active": True,
    }
    query = db.scalars.call_args.args[0]
    assert "roles.is_active IS true" in str(query)
    assert ("roles.code IN" in str(query)) is (scope is not None)
    if scope is not None:
        assert {"VOLUNTEER", "APPLICANT"} in [
            set(value)
            for value in query.compile().params.values()
            if isinstance(value, (list, set, tuple))
        ]
