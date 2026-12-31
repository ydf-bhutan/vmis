"""Profile service tests for profile creation and validation rules."""

import uuid
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.volunteers.schemas.profile import (
    OwnPersonalProfileResponse,
    PersonalProfileResponse,
    PersonalProfileUpdate,
    VolunteerProfileUpdate,
)
from app.modules.volunteers.services import profiles


def actor(*roles, permissions=()):
    if roles and not permissions:
        permissions = ("profile.update",)
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(roles), True)


def db_stub():
    db = AsyncMock()
    added = []
    db.add = Mock(side_effect=added.append)
    db.is_modified = Mock(return_value=True)
    db.added = added
    return db


def personal_row():
    return SimpleNamespace(
        user_id=uuid.uuid4(),
        first_name="Old",
        cid=None,
        cid_status=None,
        nationality_country_id=None,
        last_name=None,
        country_id=None,
        location_id=None,
        qualification_id=None,
        qualification=None,
        qualification_record=None,
        dzongkhag=None,
        gewog=None,
        village=None,
    )


@pytest.mark.parametrize("cid", ["123", "1234567890a", "123456789012"])
def test_personal_cid_requires_eleven_digits(cid):
    with pytest.raises(ValidationError):
        PersonalProfileUpdate(cid=cid)


def test_cid_is_only_in_owner_profile_response():
    assert "cid" in OwnPersonalProfileResponse.model_fields
    assert "cid" not in PersonalProfileResponse.model_fields


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "is_bhutan,status,cid,expected",
    [(True, "NO_CID", None, "NO_CID"), (False, None, "12345678901", None)],
)
async def test_nationality_controls_cid_storage(
    monkeypatch, is_bhutan, status, cid, expected
):
    db = db_stub()
    row = personal_row()
    db.get.side_effect = [row, SimpleNamespace(is_bhutan=is_bhutan, is_active=True)]
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    monkeypatch.setattr(profiles, "emit", AsyncMock())
    result = await profiles.update_personal(
        db,
        actor(permissions=("profile.update",)),
        PersonalProfileUpdate(
            nationality_country_id=uuid.uuid4(), cid_status=status, cid=cid
        ),
    )
    assert result.cid is None
    assert result.cid_status == expected
    assert profiles.emit.await_args.kwargs["recorder"] is profiles.capture
    assert "12345678901" not in str(profiles.emit.await_args.kwargs["data"])


@pytest.mark.asyncio
async def test_bhutanese_profile_requires_cid_decision(monkeypatch):
    db = db_stub()
    db.get.side_effect = [
        personal_row(),
        SimpleNamespace(is_bhutan=True, is_active=True),
    ]
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    with pytest.raises(HTTPException) as error:
        await profiles.update_personal(
            db,
            actor(permissions=("profile.update",)),
            PersonalProfileUpdate(nationality_country_id=uuid.uuid4()),
        )
    assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_personal_cid_rejects_duplicate(monkeypatch):
    db = db_stub()
    db.get.side_effect = [
        personal_row(),
        SimpleNamespace(is_bhutan=True, is_active=True),
    ]
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    monkeypatch.setattr(profiles, "find_user_by_cid", AsyncMock(return_value=object()))
    with pytest.raises(HTTPException) as error:
        await profiles.update_personal(
            db,
            actor(permissions=("profile.update",)),
            PersonalProfileUpdate(
                cid="12345678901",
                cid_status="HAS_CID",
                nationality_country_id=uuid.uuid4(),
            ),
        )
    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_personal_profile_requires_first_name_when_creating(monkeypatch):
    db = db_stub()
    db.get.return_value = None
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    with pytest.raises(HTTPException) as error:
        await profiles.update_personal(
            db, actor(permissions=("profile.update",)), PersonalProfileUpdate()
        )
    assert error.value.status_code == 422
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_personal_profile_creation_sets_full_name_and_audit(monkeypatch):
    db = db_stub()
    db.get.return_value = None
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    monkeypatch.setattr(profiles, "emit", AsyncMock())
    current = actor(permissions=("profile.update",))

    result = await profiles.update_personal(
        db,
        current,
        PersonalProfileUpdate(first_name="Ada", last_name="Lovelace"),
    )

    assert result.full_name == "Ada Lovelace"
    assert result.user_id == current.user_id
    profiles.emit.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_personal_profile_location_sets_its_country(monkeypatch):
    db = db_stub()
    location_id, country_id = uuid.uuid4(), uuid.uuid4()
    row = SimpleNamespace(
        user_id=uuid.uuid4(),
        first_name="Old",
        last_name=None,
        country_id=None,
        location_id=None,
        qualification_id=None,
        qualification=None,
        qualification_record=None,
        dzongkhag="Old area",
        gewog="Old gewog",
        village="Old village",
    )
    db.get.side_effect = [row, SimpleNamespace(is_active=True)]
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    monkeypatch.setattr(
        profiles,
        "get_location",
        AsyncMock(return_value=SimpleNamespace(country_id=country_id)),
    )
    monkeypatch.setattr(profiles, "emit", AsyncMock())

    result = await profiles.update_personal(
        db,
        actor(permissions=("profile.update",)),
        PersonalProfileUpdate(location_id=location_id),
    )

    assert result.country_id == country_id


@pytest.mark.asyncio
async def test_personal_profile_rejects_location_in_different_selected_country(
    monkeypatch,
):
    db = db_stub()
    row = SimpleNamespace(country_id=None)
    db.get.return_value = row
    location_country = uuid.uuid4()
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    monkeypatch.setattr(
        profiles,
        "get_location",
        AsyncMock(return_value=SimpleNamespace(country_id=location_country)),
    )
    with pytest.raises(HTTPException) as error:
        await profiles.update_personal(
            db,
            actor(permissions=("profile.update",)),
            PersonalProfileUpdate(location_id=uuid.uuid4(), country_id=uuid.uuid4()),
        )
    assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_personal_profile_country_change_clears_existing_location(monkeypatch):
    db = db_stub()
    row = personal_row()
    row.country_id = uuid.uuid4()
    row.location_id = uuid.uuid4()
    row.dzongkhag = "Old area"
    new_country = uuid.uuid4()
    db.get.side_effect = [row, SimpleNamespace(is_active=True)]
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    monkeypatch.setattr(profiles, "emit", AsyncMock())

    result = await profiles.update_personal(
        db,
        actor(permissions=("profile.update",)),
        PersonalProfileUpdate(country_id=new_country),
    )

    assert result.country_id == new_country
    assert result.location_id is None


def test_personal_profile_rejects_programme_fields():
    with pytest.raises(ValueError):
        PersonalProfileUpdate(qualification_id=uuid.uuid4())


@pytest.mark.asyncio
async def test_programme_profile_assigns_matching_qualification_id(monkeypatch):
    db = db_stub()
    row = SimpleNamespace(programme_id=uuid.uuid4(), qualification_id=None)
    db.get.return_value = row
    qualification = SimpleNamespace(id=uuid.uuid4(), name="High school", is_active=True)
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    monkeypatch.setattr(profiles, "emit", AsyncMock())
    monkeypatch.setattr(profiles, "account_snapshot", AsyncMock(return_value={}))
    monkeypatch.setattr(
        profiles.qualifications, "get", AsyncMock(return_value=qualification)
    )
    result = await profiles.update_volunteer(
        db,
        actor(permissions=("profile.update",)),
        VolunteerProfileUpdate(qualification_id=qualification.id),
    )
    assert result.qualification_id == qualification.id
    assert result.qualification_record is qualification


@pytest.mark.asyncio
async def test_programme_profile_rejects_missing_or_inactive_qualification(monkeypatch):
    for record in (None, SimpleNamespace(is_active=False)):
        db = db_stub()
        db.get.return_value = SimpleNamespace(
            programme_id=uuid.uuid4(), qualification_id=None
        )
        monkeypatch.setattr(profiles, "lock_users", AsyncMock())
        monkeypatch.setattr(
            profiles.qualifications, "get", AsyncMock(return_value=record)
        )
        with pytest.raises(HTTPException) as error:
            await profiles.update_volunteer(
                db,
                actor(permissions=("profile.update",)),
                VolunteerProfileUpdate(qualification_id=uuid.uuid4()),
            )
        assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_personal_profile_cannot_select_inactive_country(monkeypatch):
    db = db_stub()
    db.get.side_effect = [
        SimpleNamespace(country_id=None),
        SimpleNamespace(is_active=False),
    ]
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    with pytest.raises(HTTPException) as error:
        await profiles.update_personal(
            db,
            actor(permissions=("profile.update",)),
            PersonalProfileUpdate(country_id=uuid.uuid4()),
        )
    assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_programme_profile_requires_profile_update_permission():
    with pytest.raises(HTTPException) as error:
        await profiles.update_volunteer(
            db_stub(), actor(), VolunteerProfileUpdate(education_details="Teaching")
        )
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_volunteer_profile_creation_updates_fields_and_audits(monkeypatch):
    db = db_stub()
    db.get.side_effect = lambda *args, **kwargs: db.added[0] if db.added else None
    monkeypatch.setattr(profiles, "lock_users", AsyncMock())
    monkeypatch.setattr(profiles, "emit", AsyncMock())
    monkeypatch.setattr(profiles, "account_snapshot", AsyncMock(return_value={}))

    result = await profiles.update_volunteer(
        db,
        actor("VOLUNTEER"),
        VolunteerProfileUpdate(education_details="Outdoors"),
    )

    assert result.education_details == "Outdoors"
    assert result.programme_id is not None
    assert result.programme_created_at == result.programme_updated_at
    profiles.emit.assert_awaited_once()
    db.commit.assert_awaited_once()


def test_profile_schema_rejects_future_birth_date():
    with pytest.raises(ValueError):
        PersonalProfileUpdate(date_of_birth=date(2999, 1, 1))
