"""Coordinator role grants and assignment scope rules."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.modules.coordinators.services import assignments as service
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.roles.models import UserRole
from app.modules.users.models import UserStatus


def actor(*permissions):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(), False)


def db_with_user(*, status=UserStatus.ACTIVE, verified=True, active=()):
    db = AsyncMock()
    db.add = Mock()
    db.get.return_value = SimpleNamespace(
        status=status,
        email_verified_at=service.now() if verified else None,
    )
    db.scalars.return_value.all = Mock(return_value=list(active))
    return db


@pytest.mark.asyncio
async def test_role_grant_requires_seeded_active_coordinator_role():
    db = AsyncMock()
    db.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        await service.ensure_role(db, actor(), uuid.uuid4(), "CLUSTER_COORDINATOR")
    assert error.value.status_code == 503
    db.add.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("existing", [None, "expired", "live"])
async def test_role_grant_creates_or_renews_relation(monkeypatch, existing):
    db = AsyncMock()
    db.add = Mock()
    role = SimpleNamespace(id=uuid.uuid4())
    db.scalar.return_value = role
    relation = (
        None
        if existing is None
        else SimpleNamespace(
            expires_at=service.now() if existing == "expired" else None,
            assigned_by_user_id=None,
        )
    )
    db.get.return_value = relation
    emit = AsyncMock()
    monkeypatch.setattr(service, "emit", emit)
    reviewer, user_id = actor(), uuid.uuid4()

    await service.ensure_role(db, reviewer, user_id, "CLUSTER_COORDINATOR")

    if existing is None:
        granted = db.add.call_args.args[0]
        assert isinstance(granted, UserRole)
        assert granted.assigned_by_user_id == reviewer.user_id
        assert granted.granted_by_assignment is True
    elif existing == "expired":
        assert relation.expires_at is None
        assert relation.assigned_by_user_id == reviewer.user_id
        db.add.assert_not_called()
    else:
        db.add.assert_not_called()
    emit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,verified,expected",
    [(UserStatus.DEACTIVATED, True, "active"), (UserStatus.ACTIVE, False, "verified")],
)
async def test_assignment_requires_active_verified_applicant(
    status, verified, expected
):
    db = db_with_user(status=status, verified=verified)
    settings = get_settings().model_copy(
        update={"onboarding_require_verified_email_for_applications": True}
    )
    with pytest.raises(HTTPException) as error:
        await service.create_assignment(
            db, actor(), settings, uuid.uuid4(), organization_id=uuid.uuid4()
        )
    assert error.value.status_code == 409
    assert expected in error.value.detail
    db.add.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("scope", ["organization", "area"])
async def test_new_assignment_grants_matching_role_and_emits_event(monkeypatch, scope):
    db = db_with_user()
    reviewer, user_id, target_id = actor(), uuid.uuid4(), uuid.uuid4()
    active_org = AsyncMock()
    validate_area = AsyncMock()
    ensure_volunteer = AsyncMock()
    monkeypatch.setattr(service, "ensure_volunteer_access", ensure_volunteer)
    ensure_role = AsyncMock()
    emit = AsyncMock()
    monkeypatch.setattr(service, "active_organization", active_org)
    monkeypatch.setattr(service, "validate_area", validate_area)
    monkeypatch.setattr(service, "ensure_role", ensure_role)
    monkeypatch.setattr(service, "emit", emit)

    row = await service.create_assignment(
        db,
        reviewer,
        get_settings(),
        user_id,
        organization_id=target_id if scope == "organization" else None,
        area_id=target_id if scope == "area" else None,
        application_id=uuid.uuid4(),
    )

    assert row.user_id == user_id
    assert row.source == "APPLICATION"
    expected_role = (
        "CLUSTER_COORDINATOR" if scope == "organization" else "DZONGKHAG_COORDINATOR"
    )
    ensure_role.assert_awaited_once_with(db, reviewer, user_id, expected_role)
    ensure_volunteer.assert_awaited_once_with(db, reviewer, user_id)
    (active_org if scope == "organization" else validate_area).assert_awaited_once()
    emit.assert_awaited_once()
    db.add.assert_called_once_with(row)


@pytest.mark.asyncio
@pytest.mark.parametrize("area", [False, True])
@pytest.mark.parametrize("same_user", [False, True])
async def test_assignment_rejects_an_existing_active_target(
    monkeypatch, area, same_user
):
    user_id = uuid.uuid4()
    existing = SimpleNamespace(user_id=user_id if same_user else uuid.uuid4())
    db = db_with_user(active=[existing])
    monkeypatch.setattr(service, "active_organization", AsyncMock())
    monkeypatch.setattr(service, "validate_area", AsyncMock())
    with pytest.raises(HTTPException) as error:
        await service.create_assignment(
            db,
            actor(),
            get_settings(),
            user_id,
            organization_id=None if area else uuid.uuid4(),
            area_id=uuid.uuid4() if area else None,
        )
    assert error.value.status_code == 409
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_manual_assignment_requires_permission_before_policy_check():
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.manual_assign(
            db,
            actor(),
            get_settings(),
            uuid.uuid4(),
            uuid.uuid4(),
            area=True,
        )
    assert error.value.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_manual_assignment_respects_policy_switch():
    settings = get_settings().model_copy(
        update={"onboarding_allow_manual_coordinator_assignment": False}
    )
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.manual_assign(
            db,
            actor("coordinators.assignments.manage"),
            settings,
            uuid.uuid4(),
            uuid.uuid4(),
            area=True,
        )
    assert error.value.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("area", [False, True])
async def test_manual_assignment_passes_selected_target(monkeypatch, area):
    db = AsyncMock()
    reviewer = actor("coordinators.assignments.manage")
    user_id, target_id = uuid.uuid4(), uuid.uuid4()
    settings = get_settings().model_copy(
        update={"onboarding_allow_manual_coordinator_assignment": True}
    )
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    create = AsyncMock(return_value="assigned")
    monkeypatch.setattr(service, "create_assignment", create)

    assert (
        await service.manual_assign(
            db, reviewer, settings, user_id, target_id, area=area
        )
        == "assigned"
    )
    assert create.await_args.kwargs["area_id"] == (target_id if area else None)
    assert create.await_args.kwargs["organization_id"] == (None if area else target_id)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_deactivation_requires_management_permission():
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.deactivate(db, actor(), uuid.uuid4(), area=False)
    assert error.value.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("active", [False, True])
async def test_deactivation_rechecks_live_assignment_under_lock(monkeypatch, active):
    db = AsyncMock()
    reviewer = actor("coordinators.assignments.manage")
    row = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        is_active=active,
        ended_at=None,
    )
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    emit = AsyncMock()
    monkeypatch.setattr(service, "emit", emit)

    if active:
        assert await service.deactivate(db, reviewer, row.id, area=False) is row
        assert row.is_active is False
        assert row.ended_at is not None
        emit.assert_awaited_once()
        db.commit.assert_awaited_once()
    else:
        with pytest.raises(HTTPException) as error:
            await service.deactivate(db, reviewer, row.id, area=False)
        assert error.value.status_code == 409
        db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("area", [False, True])
@pytest.mark.parametrize("case", ["remaining", "independent", "managed", "missing"])
async def test_only_unused_assignment_managed_coordinator_role_is_revoked(
    monkeypatch, area, case
):
    db = AsyncMock()
    user_id = uuid.uuid4()
    role = SimpleNamespace(id=uuid.uuid4())
    db.scalar.side_effect = [uuid.uuid4()] if case == "remaining" else [None, role]
    relation = (
        None
        if case == "missing"
        else SimpleNamespace(granted_by_assignment=case == "managed")
    )
    db.get.return_value = relation
    emit = AsyncMock()
    monkeypatch.setattr(service, "emit", emit)
    await service.revoke_assignment_role_if_unused(db, actor(), user_id, area=area)
    if case == "managed":
        db.delete.assert_awaited_once_with(relation)
        assert emit.await_args.args[4] == "ROLE_REVOKED"
        assert emit.await_args.kwargs["data"]["role"] == (
            "DZONGKHAG_COORDINATOR" if area else "CLUSTER_COORDINATOR"
        )
    else:
        db.delete.assert_not_awaited()
        emit.assert_not_awaited()
