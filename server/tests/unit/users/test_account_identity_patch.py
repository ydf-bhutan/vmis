import uuid
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.modules.users.routers.account import edit_account
from app.modules.users.schemas.identity import AccountIdentityUpdate


@pytest.mark.parametrize(
    "payload", [{"username": "NEW.Name"}, {"first_name": "Pema"}, {"last_name": None}]
)
def test_identity_patch_preserves_omitted_fields(payload):
    data = AccountIdentityUpdate(**payload)
    assert data.model_fields_set == payload.keys()
    assert data.model_dump(exclude_unset=True) == {
        key: value.lower() if key == "username" else value
        for key, value in payload.items()
    }


@pytest.mark.parametrize(
    "payload",
    [
        {"username": None},
        {"first_name": None},
        {"first_name": " "},
        {"username": "bad username"},
        {"email": "new@example.test"},
        {"roles": ["ADMIN"]},
        {"user_id": str(uuid.uuid4())},
        {"qualification_id": str(uuid.uuid4())},
    ],
)
def test_identity_patch_rejects_invalid_and_unrelated_fields(payload):
    with pytest.raises(ValidationError):
        AccountIdentityUpdate(**payload)


@pytest.mark.asyncio
async def test_account_patch_sends_only_edited_fields_to_owner_service(monkeypatch):
    writer = AsyncMock()
    summary = AsyncMock(return_value={"account": "same owner"})
    monkeypatch.setattr("app.modules.users.routers.account.update_personal", writer)
    monkeypatch.setattr("app.modules.users.routers.account.settings_view", summary)
    db, actor, user = object(), object(), object()
    result = await edit_account(
        AccountIdentityUpdate(username="Updated.Name"), user, actor, db
    )
    saved = writer.await_args.args[2]
    assert writer.await_args.args[:2] == (db, actor)
    assert saved.model_dump(exclude_unset=True) == {"username": "updated.name"}
    assert result["data"] == {"account": "same owner"}
