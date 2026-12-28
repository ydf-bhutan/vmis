"""Volunteer enrolment happens on approval and keeps coordinator roles."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.users.models import User, UserStatus
from app.modules.volunteers.schemas.applications import Decision
from app.modules.volunteers.services import registration


def account(*, status=UserStatus.ACTIVE, verified=True):
    return SimpleNamespace(
        id=uuid.uuid4(),
        status=status,
        deleted_at=None,
        email_verified_at=now() if verified else None,
        volunteer_enrolled_at=None,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role", ["USER", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"]
)
async def test_approval_enrolls_once_and_keeps_coordinator_roles(monkeypatch, role):
    grants = {registration.REVIEW_PERMISSION}
    reviewer, applicant = account(), account()
    actor = WorkflowActor(reviewer.id, frozenset(grants), frozenset({"ADMIN"}), True)
    application = SimpleNamespace(id=uuid.uuid4(), status="PENDING")
    profile = SimpleNamespace(updated_at=now())
    volunteer = SimpleNamespace(
        id=uuid.uuid4(), code="VOLUNTEER", is_active=True, permissions=[]
    )
    accounts = {reviewer.id: reviewer, applicant.id: applicant}
    db = AsyncMock()
    db.get.side_effect = lambda model, identifier, **_: (
        accounts[identifier] if model is User else profile
    )
    db.scalar.side_effect = [applicant.id, application, volunteer.id]
    assign, emit = AsyncMock(), AsyncMock()
    for name, value in {
        "lock_users": AsyncMock(),
        "get_user_permission_codes": AsyncMock(return_value=grants),
        "calculate": AsyncMock(return_value=SimpleNamespace(profile_complete=True)),
        "current_role_code": AsyncMock(return_value=role),
        "get_role": AsyncMock(return_value=volunteer),
        "assign_account_role": assign,
        "emit": emit,
    }.items():
        monkeypatch.setattr(registration, name, value)
    decision = Decision(
        status="APPROVED", expected_profile_updated_at=profile.updated_at
    )

    await registration.decide(db, actor, get_settings(), application.id, decision)

    enrolled_at = applicant.volunteer_enrolled_at
    assert enrolled_at is not None
    assert application.status == "APPROVED"
    actions = [call.args[4] for call in emit.await_args_list]
    if role == "USER":
        assign.assert_awaited_once_with(
            db, applicant.id, volunteer, assigned_by=reviewer.id
        )
        assert actions == ["ROLE_GRANTED", "APPROVED"]
    else:
        assign.assert_not_awaited()
        assert actions == ["APPROVED"]

    # Repeating the decision changes nothing and records nothing.
    db.scalar.side_effect = [applicant.id, application]
    await registration.decide(db, actor, get_settings(), application.id, decision)
    assert applicant.volunteer_enrolled_at == enrolled_at
    assert len(emit.await_args_list) == len(actions)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,verified", [(UserStatus.DEACTIVATED, True), (UserStatus.ACTIVE, False)]
)
async def test_only_active_verified_accounts_can_apply(monkeypatch, status, verified):
    db = AsyncMock()
    db.add = Mock()
    user = account(status=status, verified=verified)
    actor = WorkflowActor(
        user.id, frozenset({"profile.update"}), frozenset({"USER"}), verified
    )
    emit = AsyncMock()
    monkeypatch.setattr(registration, "emit", emit)

    with pytest.raises(HTTPException) as error:
        await registration.apply_submission(db, actor, user, get_settings())

    assert error.value.status_code == 409
    assert user.volunteer_enrolled_at is None
    db.add.assert_not_called()
    emit.assert_not_awaited()
