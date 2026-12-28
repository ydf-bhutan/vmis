import re
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.modules.users.schemas import VolunteerRegister
from app.modules.users.schemas.identity import UsernameAvailabilityInput
from app.modules.users.services import usernames, volunteers


@pytest.mark.parametrize(
    "first,last,prefix",
    [
        ("Purna", "Bahadur Rana", "purna.bahadur.rana."),
        ("  José  ", "O’Neil", "jose.oneil."),
        ("བཀྲ་ཤིས", None, "volunteer."),
        ("A" * 100, "B" * 100, "a" * 60 + "."),
    ],
)
def test_generated_username_is_valid_bounded_and_name_based(first, last, prefix):
    value = usernames.generated_username(first, last)
    assert value.startswith(prefix)
    assert re.fullmatch(r"[a-z0-9_.-]{3,100}", value)
    assert len(value.rsplit(".", 1)[1]) == 12


@pytest.mark.parametrize("value", ["ab", "x" * 101, "has space", "<script>", "བཀྲ"])
def test_availability_rejects_invalid_usernames(value):
    with pytest.raises(ValueError):
        UsernameAvailabilityInput(username=value)


def username_error():
    original = Exception("synthetic conflict")
    original.constraint_name = "uq_users_username_lower"
    return IntegrityError("INSERT", {}, original)


@pytest.mark.asyncio
async def test_generated_collision_is_retried_without_rehashing_or_partial_accounts(
    monkeypatch,
):
    db = AsyncMock()
    db.add = Mock()
    db.flush.side_effect = [username_error(), None]
    capture = AsyncMock()
    monkeypatch.setattr(volunteers, "capture", capture)
    monkeypatch.setattr(volunteers, "find_duplicate", AsyncMock(return_value=None))
    monkeypatch.setattr(
        volunteers,
        "get_default_role",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        volunteers,
        "generated_username",
        Mock(side_effect=["pema.dorji.collision", "pema.dorji.unique"]),
    )
    hashing = Mock(return_value="synthetic-hash")
    monkeypatch.setattr(volunteers, "hash_password", hashing)

    def persisted(user):
        user.id = uuid.uuid4()

    db.add.side_effect = persisted
    result = await volunteers.register_applicant(
        db,
        VolunteerRegister(
            email="new@example.com",
            first_name="Pema",
            last_name="Dorji",
            password="synthetic-long-password",
        ),
    )
    assert result.username == "pema.dorji.unique"
    assert db.flush.await_count == 2 and db.rollback.await_count == 1
    db.commit.assert_awaited_once()
    capture.assert_awaited_once()
    assert hashing.call_count == 1
    assert db.add.call_args_list[0].args[0] is not db.add.call_args_list[1].args[0]


@pytest.mark.asyncio
async def test_explicit_username_collision_is_not_silently_renamed(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    db.flush.side_effect = username_error()
    capture = AsyncMock()
    monkeypatch.setattr(volunteers, "capture", capture)
    monkeypatch.setattr(volunteers, "find_duplicate", AsyncMock(return_value=None))
    monkeypatch.setattr(
        volunteers,
        "get_default_role",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        volunteers, "hash_password", Mock(return_value="synthetic-hash")
    )
    with pytest.raises(HTTPException) as error:
        await volunteers.register_applicant(
            db,
            VolunteerRegister(
                email="new@example.com",
                username="chosen.name",
                first_name="Pema",
                password="synthetic-long-password",
            ),
        )
    assert error.value.status_code == 409
    db.commit.assert_not_awaited()
    capture.assert_not_awaited()
