"""SDGs use the mounted shared catalog implementation; numbering is DB-owned."""

import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.modules.sdgs.models import Sdg
from app.modules.sdgs.schemas import SdgCreate
from app.shared import catalog_service as service


@pytest.mark.asyncio
async def test_create_sdg_leaves_number_to_database():
    session = AsyncMock()
    session.scalar.return_value = None
    session.add = Mock()
    result = await service.create_record(
        session,
        Sdg,
        SdgCreate(
            name=" Affordable and Clean Energy ", description=" Sustainable energy. "
        ),
        "SDG",
    )
    assert result.name == "Affordable and Clean Energy"
    assert result.description == "Sustainable energy."
    assert result.is_active is True
    assert result.goal_number is None
    assert Sdg.__table__.c.goal_number.identity is not None
    session.add.assert_called_once_with(result)
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(result)


@pytest.mark.asyncio
async def test_create_sdg_rejects_duplicate_name():
    session = AsyncMock()
    session.scalar.return_value = uuid.uuid4()
    with pytest.raises(HTTPException) as error:
        await service.create_record(session, Sdg, SdgCreate(name="Existing"), "SDG")
    assert error.value.status_code == 409
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_sdg():
    row = Sdg(id=uuid.uuid4(), goal_number=1, name="Old SDG", is_active=True)
    session = AsyncMock()
    session.scalar.side_effect = [row, None]
    result = await service.update_record(
        session,
        Sdg,
        row.id,
        SdgCreate(name="Updated SDG", description="Updated"),
        "SDG",
    )
    assert result.goal_number == 1
    assert result.name == "Updated SDG"
    assert result.description == "Updated"
    assert result.is_active is True
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(row)


@pytest.mark.asyncio
async def test_set_sdg_status():
    row = Sdg(id=uuid.uuid4(), goal_number=1, name="SDG", is_active=True)
    session = AsyncMock()
    session.scalar.return_value = row
    result = await service.update_status(session, Sdg, row.id, False, "SDG")
    assert result.is_active is False
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_sdg():
    row = Sdg(id=uuid.uuid4(), goal_number=1, name="Unused")
    session = AsyncMock()
    session.scalar.return_value = row
    await service.delete_record(session, Sdg, row.id, "SDG")
    session.delete.assert_awaited_once_with(row)
    session.commit.assert_awaited_once()


@pytest.mark.parametrize("number", [0, -1])
def test_sdg_number_is_validated_when_supplied(number):
    with pytest.raises(ValidationError):
        SdgCreate(number=number, name="Invalid")


@pytest.mark.parametrize("name", ["", "   ", "a" * 256])
def test_sdg_name_is_validated(name):
    with pytest.raises(ValidationError):
        SdgCreate(name=name)


def test_sdg_name_accepts_the_standard_255_character_limit():
    assert SdgCreate(name="a" * 255).name == "a" * 255


@pytest.mark.asyncio
async def test_sdg_not_found():
    session = AsyncMock()
    session.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        await service.get_record(session, Sdg, uuid.uuid4(), "SDG")
    assert error.value.status_code == 404


def test_sdg_number_and_status_cannot_be_supplied_in_catalog_payload():
    for field, value in [("number", 7), ("goal_number", 7), ("is_active", False)]:
        with pytest.raises(ValidationError):
            SdgCreate(name="New SDG", **{field: value})


@pytest.mark.asyncio
async def test_create_sdg_rolls_back_duplicate_race():
    session = AsyncMock()
    session.scalar.return_value = None
    session.add = Mock()
    duplicate = Exception("synthetic unique conflict")
    duplicate.sqlstate = "23505"
    session.commit.side_effect = IntegrityError("INSERT", {}, duplicate)
    with pytest.raises(HTTPException) as error:
        await service.create_record(session, Sdg, SdgCreate(name="New SDG"), "SDG")
    assert error.value.status_code == 409
    session.rollback.assert_awaited_once()
