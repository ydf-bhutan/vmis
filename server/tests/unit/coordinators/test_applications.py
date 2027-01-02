"""Coordinator target and approval rules without database infrastructure."""

import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.modules.coordinators.schemas.application import (
    CoordinatorApplicationCreate,
    CoordinatorApplicationUpdate,
)
from app.modules.coordinators.services import applications as service
from app.modules.onboarding.services.common import WorkflowActor


def actor(*permissions, verified=True):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(), verified)


@pytest.mark.asyncio
async def test_applicant_cannot_read_another_users_application(monkeypatch):
    monkeypatch.setattr(
        service.org_repo,
        "get",
        AsyncMock(return_value=SimpleNamespace(applicant_user_id=uuid.uuid4())),
    )
    with pytest.raises(HTTPException) as error:
        await service.owned(AsyncMock(), actor(), uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_applicant_can_read_own_application(monkeypatch):
    applicant = actor()
    row = SimpleNamespace(applicant_user_id=applicant.user_id)
    monkeypatch.setattr(service.org_repo, "get", AsyncMock(return_value=row))
    assert await service.owned(AsyncMock(), applicant, uuid.uuid4(), lock=True) is row


@pytest.mark.asyncio
async def test_detail_includes_ordered_application_history():
    stamp = service.now()
    applicant_id = uuid.uuid4()
    row = SimpleNamespace(
        id=uuid.uuid4(),
        created_at=stamp,
        updated_at=stamp,
        applicant_user_id=applicant_id,
        application_type="ADMINISTRATIVE_AREA",
        organization_id=None,
        organization_registration_request_id=None,
        administrative_area_id=uuid.uuid4(),
        designation=None,
        reason="Community service",
        organization_affiliation_confirmed=None,
        supporting_file_id=uuid.uuid4(),
        psea_certificate_file_id=uuid.uuid4(),
        psea_status="PENDING",
        psea_review_comment=None,
        psea_version=1,
        status="PENDING",
        submitted_at=stamp,
        reviewed_by_user_id=None,
        reviewed_at=None,
        review_comment=None,
    )
    action = SimpleNamespace(
        id=uuid.uuid4(),
        action="SUBMITTED",
        actor_user_id=applicant_id,
        comment=None,
        created_at=stamp,
    )
    db = AsyncMock()
    db.scalars.return_value = [action]

    result = await service.detail(db, row)

    assert result.actions[0].action == "SUBMITTED"
    assert result.applicant_user_id == applicant_id
    assert "ORDER BY" in str(db.scalars.call_args.args[0])


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["SUBMITTED", "UPDATED"])
async def test_history_emits_safe_snapshot_and_review_hint(monkeypatch, action):
    applicant = actor()
    row = SimpleNamespace(
        id=uuid.uuid4(),
        applicant_user_id=applicant.user_id,
        status="PENDING",
        application_type="ORGANIZATION",
        organization_id=uuid.uuid4(),
        administrative_area_id=None,
        supporting_file_id=None,
        psea_certificate_file_id=None,
        psea_status=None,
        psea_version=0,
    )
    db = AsyncMock()
    db.add = Mock()
    emit = AsyncMock()
    monkeypatch.setattr(service, "emit", emit)

    await service.history(db, applicant, row, action, previous="REVISION_REQUIRED")

    history = db.add.call_args_list[0].args[0]
    assert history.snapshot["organization_id"] == str(row.organization_id)
    assert "reason" not in history.snapshot
    emit.assert_awaited_once()
    assert db.add.call_count == (2 if action == "SUBMITTED" else 1)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("application_type", "role_code"),
    [
        ("ORGANIZATION", "CLUSTER_COORDINATOR"),
        ("ADMINISTRATIVE_AREA", "DZONGKHAG_COORDINATOR"),
    ],
)
async def test_psea_review_requires_current_submission_and_independent_reviewer(
    monkeypatch,
    application_type,
    role_code,
):
    reviewer = actor(
        "coordinators.applications.read_all",
        "coordinators.applications.approve",
    )
    row = SimpleNamespace(
        id=uuid.uuid4(),
        applicant_user_id=reviewer.user_id,
        status="APPROVED",
        application_type=application_type,
        psea_status="PENDING",
        psea_version=2,
    )

    @asynccontextmanager
    async def transaction(_db):
        yield

    monkeypatch.setattr(service, "mutation", transaction)
    monkeypatch.setattr(service.org_repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "require_submission_owner", AsyncMock())
    history = AsyncMock()
    ensure_role = AsyncMock()
    monkeypatch.setattr(service, "history", history)
    monkeypatch.setattr(service, "ensure_role", ensure_role)
    db = AsyncMock()
    db.scalar.return_value = uuid.uuid4()

    with pytest.raises(HTTPException) as error:
        await service.review_psea(db, reviewer, row.id, "APPROVED", 2, None)
    assert error.value.status_code == 403
    row.applicant_user_id = uuid.uuid4()
    with pytest.raises(HTTPException) as error:
        await service.review_psea(db, reviewer, row.id, "APPROVED", 1, None)
    assert error.value.status_code == 409
    history.assert_not_called()
    ensure_role.assert_not_awaited()
    assert row.psea_status == "PENDING"

    await service.review_psea(db, reviewer, row.id, "APPROVED", 2, None)
    assert row.psea_status == "APPROVED"
    ensure_role.assert_awaited_once_with(db, reviewer, row.applicant_user_id, role_code)
    history.assert_awaited_once_with(
        db, reviewer, row, "PSEA_APPROVED", None, previous="PENDING"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("already_assigned", [False, True])
async def test_area_application_needs_valid_area_and_no_live_assignment(
    monkeypatch, already_assigned
):
    db = AsyncMock()
    applicant = actor()
    area_id = uuid.uuid4()
    validate_area = AsyncMock()
    monkeypatch.setattr(service, "validate_area", validate_area)
    monkeypatch.setattr(
        service.repo,
        "assignment_exists",
        AsyncMock(return_value=already_assigned),
    )
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ADMINISTRATIVE_AREA",
        administrative_area_id=area_id,
        reason="Community service",
    )
    if already_assigned:
        with pytest.raises(HTTPException) as error:
            await service.validate_target(db, applicant, data)
        assert error.value.status_code == 409
    else:
        assert await service.validate_target(db, applicant, data) is None
    validate_area.assert_awaited_once_with(db, area_id)


@pytest.mark.asyncio
async def test_org_application_rejects_another_owners_request(monkeypatch):
    applicant = actor()
    request_id = uuid.uuid4()
    monkeypatch.setattr(
        service.org_repo,
        "get",
        AsyncMock(return_value=SimpleNamespace(applicant_user_id=uuid.uuid4())),
    )
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ORGANIZATION",
        organization_registration_request_id=request_id,
        reason="Community service",
    )
    with pytest.raises(HTTPException) as error:
        await service.validate_target(AsyncMock(), applicant, data)
    assert error.value.status_code == 403


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["REJECTED", "CANCELLED"])
async def test_org_application_rejects_closed_request(monkeypatch, status):
    applicant = actor()
    monkeypatch.setattr(
        service.org_repo,
        "get",
        AsyncMock(
            return_value=SimpleNamespace(
                applicant_user_id=applicant.user_id, status=status
            )
        ),
    )
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ORGANIZATION",
        organization_registration_request_id=uuid.uuid4(),
        reason="Community service",
    )
    with pytest.raises(HTTPException) as error:
        await service.validate_target(AsyncMock(), applicant, data)
    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_org_request_with_approved_org_resolves_target(monkeypatch):
    applicant = actor()
    org_id = uuid.uuid4()
    monkeypatch.setattr(
        service.org_repo,
        "get",
        AsyncMock(
            return_value=SimpleNamespace(
                applicant_user_id=applicant.user_id,
                status="APPROVED",
                approved_organization_id=org_id,
            )
        ),
    )
    active = AsyncMock()
    monkeypatch.setattr(service, "active_organization", active)
    monkeypatch.setattr(
        service.repo, "assignment_exists", AsyncMock(return_value=False)
    )
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ORGANIZATION",
        organization_registration_request_id=uuid.uuid4(),
        reason="Community service",
    )
    assert await service.validate_target(AsyncMock(), applicant, data) == org_id
    active.assert_awaited_once()


@pytest.mark.asyncio
async def test_pending_owned_org_request_can_be_application_target(monkeypatch):
    applicant = actor()
    monkeypatch.setattr(
        service.org_repo,
        "get",
        AsyncMock(
            return_value=SimpleNamespace(
                applicant_user_id=applicant.user_id,
                status="PENDING",
                approved_organization_id=None,
            )
        ),
    )
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ORGANIZATION",
        organization_registration_request_id=uuid.uuid4(),
        reason="Community service",
    )
    assert await service.validate_target(AsyncMock(), applicant, data) is None


@pytest.mark.asyncio
async def test_org_application_checks_active_org_and_current_assignment(monkeypatch):
    db = AsyncMock()
    applicant = actor()
    org_id = uuid.uuid4()
    active = AsyncMock()
    assignment = AsyncMock(return_value=True)
    monkeypatch.setattr(service, "active_organization", active)
    monkeypatch.setattr(service.repo, "assignment_exists", assignment)
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ORGANIZATION",
        organization_id=org_id,
        reason="Community service",
    )
    with pytest.raises(HTTPException) as error:
        await service.validate_target(db, applicant, data)
    assert error.value.status_code == 409
    active.assert_awaited_once_with(db, org_id, lock=True)
    assignment.assert_awaited_once()


@pytest.mark.asyncio
async def test_supporting_file_is_promoted_for_coordinator_purpose():
    files = AsyncMock()
    applicant = actor()
    file_id = uuid.uuid4()
    await service.attach(files, applicant, file_id)
    files.promote_file.assert_awaited_once_with(
        applicant, file_id, allowed_purposes={"COORDINATOR_DOCUMENT"}
    )


@pytest.mark.asyncio
async def test_submission_requires_verified_email_when_policy_enabled():
    settings = get_settings().model_copy(
        update={"onboarding_require_verified_email_for_applications": True}
    )
    db = AsyncMock()
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ADMINISTRATIVE_AREA",
        administrative_area_id=uuid.uuid4(),
        reason="Community service",
    )
    with pytest.raises(HTTPException) as error:
        await service.submit(db, actor(verified=False), settings, data, AsyncMock())
    assert error.value.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_verified_applicant_submission_records_history(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    applicant = actor()
    area_id = uuid.uuid4()
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ADMINISTRATIVE_AREA",
        administrative_area_id=area_id,
        reason="Community service",
    )
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "validate_target", AsyncMock(return_value=None))
    monkeypatch.setattr(service, "attach", AsyncMock())
    history = AsyncMock()
    monkeypatch.setattr(service, "history", history)

    row = await service.submit(db, applicant, get_settings(), data, AsyncMock())

    assert row.applicant_user_id == applicant.user_id
    assert row.administrative_area_id == area_id
    db.add.assert_called_once_with(row)
    history.assert_awaited_once_with(db, applicant, row, "SUBMITTED")
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_org_submission_uses_resolved_target_and_promotes_letter(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    applicant = actor()
    org_id = uuid.uuid4()
    data = CoordinatorApplicationCreate(
        supporting_file_id=uuid.uuid4(),
        application_type="ORGANIZATION",
        organization_registration_request_id=uuid.uuid4(),
        reason="Community service",
    )
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "validate_target", AsyncMock(return_value=org_id))
    monkeypatch.setattr(service, "attach", AsyncMock())
    monkeypatch.setattr(service, "history", AsyncMock())
    files = AsyncMock()

    row = await service.submit(db, applicant, get_settings(), data, files)

    assert row.organization_id == org_id
    service.attach.assert_awaited_once_with(files, applicant, data.supporting_file_id)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_only_revision_required_application_can_be_edited(monkeypatch):
    db = AsyncMock()
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(
        service, "owned", AsyncMock(return_value=SimpleNamespace(status="PENDING"))
    )
    with pytest.raises(HTTPException) as error:
        await service.edit(
            db,
            actor(),
            get_settings(),
            uuid.uuid4(),
            CoordinatorApplicationUpdate(designation="Lead"),
            AsyncMock(),
        )
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_edit_updates_revision_required_application(monkeypatch):
    db = AsyncMock()
    applicant = actor()
    row = SimpleNamespace(
        status="REVISION_REQUIRED", designation=None, application_type="ORGANIZATION"
    )
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "owned", AsyncMock(return_value=row))
    history = AsyncMock()
    monkeypatch.setattr(service, "history", history)

    result = await service.edit(
        db,
        applicant,
        get_settings(),
        uuid.uuid4(),
        CoordinatorApplicationUpdate(designation="Lead"),
        AsyncMock(),
    )

    assert result is row
    assert row.designation == "Lead"
    history.assert_awaited_once_with(
        db, applicant, row, "UPDATED", changed_fields=["designation"]
    )
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_edit_promotes_replacement_documents(monkeypatch):
    db = AsyncMock()
    applicant = actor()
    row = SimpleNamespace(
        status="REVISION_REQUIRED",
        application_type="ORGANIZATION",
        supporting_file_id=uuid.uuid4(),
    )
    support_id = uuid.uuid4()
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "owned", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "history", AsyncMock())
    attach = AsyncMock()
    monkeypatch.setattr(service, "attach", attach)
    files = AsyncMock()

    await service.edit(
        db,
        applicant,
        get_settings(),
        uuid.uuid4(),
        CoordinatorApplicationUpdate(supporting_file_id=support_id),
        files,
    )

    attach.assert_awaited_once_with(files, applicant, support_id)
    assert row.supporting_file_id == support_id


@pytest.mark.asyncio
async def test_rejection_requires_review_reason(monkeypatch):
    reviewer = actor("coordinators.applications.reject")
    row = SimpleNamespace(
        id=uuid.uuid4(), applicant_user_id=uuid.uuid4(), status="PENDING"
    )
    monkeypatch.setattr(service.org_repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.review(db, reviewer, get_settings(), row.id, "REJECTED", None)
    assert error.value.status_code == 422
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action,status", [("RESUBMITTED", "PENDING"), ("CANCELLED", "CANCELLED")]
)
async def test_owner_action_updates_allowed_revision(monkeypatch, action, status):
    db = AsyncMock()
    applicant = actor()
    row = SimpleNamespace(
        status="REVISION_REQUIRED",
        submitted_at=None,
        reviewed_by_user_id=uuid.uuid4(),
        reviewed_at=service.now(),
        review_comment="Please revise",
    )
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "owned", AsyncMock(return_value=row))
    history = AsyncMock()
    monkeypatch.setattr(service, "history", history)

    assert await service.owner_action(db, applicant, uuid.uuid4(), action) is row

    assert row.status == status
    if action == "RESUBMITTED":
        assert row.submitted_at is not None
        assert row.reviewed_by_user_id is None
        assert row.review_comment is None
    history.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_review_requires_target_permission_before_database_access():
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.review(
            db, actor(), get_settings(), uuid.uuid4(), "APPROVED", None
        )
    assert error.value.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_approval_waits_for_related_organization_request(monkeypatch):
    reviewer = actor("coordinators.applications.approve")
    row = SimpleNamespace(
        id=uuid.uuid4(),
        applicant_user_id=uuid.uuid4(),
        organization_registration_request_id=uuid.uuid4(),
        status="PENDING",
    )
    request = SimpleNamespace(status="PENDING", approved_organization_id=None)
    get = AsyncMock(side_effect=[row, row, request])
    monkeypatch.setattr(service.org_repo, "get", get)
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    create_assignment = AsyncMock()
    monkeypatch.setattr(service, "create_assignment", create_assignment)
    db = AsyncMock()

    with pytest.raises(HTTPException) as error:
        await service.review(
            db, reviewer, get_settings(), row.id, "APPROVED", "Approved"
        )

    assert error.value.status_code == 409
    create_assignment.assert_not_awaited()
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_approval_creates_assignment_and_review_history(monkeypatch):
    reviewer = actor("coordinators.applications.approve")
    applicant_id, org_id = uuid.uuid4(), uuid.uuid4()
    row = SimpleNamespace(
        id=uuid.uuid4(),
        applicant_user_id=applicant_id,
        organization_registration_request_id=None,
        organization_id=org_id,
        administrative_area_id=None,
        status="PENDING",
    )
    monkeypatch.setattr(service.org_repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    assignment = AsyncMock()
    history = AsyncMock()
    monkeypatch.setattr(service, "create_assignment", assignment)
    monkeypatch.setattr(service, "history", history)
    db = AsyncMock()

    result = await service.review(
        db, reviewer, get_settings(), row.id, "APPROVED", "Approved"
    )

    assert result is row
    assert row.status == "APPROVED"
    assert row.reviewed_by_user_id == reviewer.user_id
    assignment.assert_awaited_once_with(
        db,
        reviewer,
        get_settings(),
        applicant_id,
        organization_id=org_id,
        area_id=None,
        application_id=row.id,
    )
    history.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_approval_requires_current_applicant_account(monkeypatch):
    reviewer = actor("coordinators.applications.approve")
    row = SimpleNamespace(id=uuid.uuid4(), applicant_user_id=None, status="PENDING")
    monkeypatch.setattr(service.org_repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.review(db, reviewer, get_settings(), row.id, "APPROVED", None)
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_approved_org_request_supplies_assignment_target(monkeypatch):
    reviewer = actor("coordinators.applications.approve")
    org_id = uuid.uuid4()
    row = SimpleNamespace(
        id=uuid.uuid4(),
        applicant_user_id=uuid.uuid4(),
        organization_registration_request_id=uuid.uuid4(),
        organization_id=None,
        administrative_area_id=None,
        status="PENDING",
    )
    request = SimpleNamespace(status="APPROVED", approved_organization_id=org_id)
    monkeypatch.setattr(
        service.org_repo, "get", AsyncMock(side_effect=[row, row, request])
    )
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    assignment = AsyncMock()
    monkeypatch.setattr(service, "create_assignment", assignment)
    monkeypatch.setattr(service, "history", AsyncMock())
    db = AsyncMock()

    await service.review(db, reviewer, get_settings(), row.id, "APPROVED", None)

    assert row.organization_id == org_id
    assert assignment.await_args.kwargs["organization_id"] == org_id
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_rejection_with_reason_records_review_without_assignment(monkeypatch):
    reviewer = actor("coordinators.applications.reject")
    row = SimpleNamespace(
        id=uuid.uuid4(), applicant_user_id=uuid.uuid4(), status="PENDING"
    )
    monkeypatch.setattr(service.org_repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    assignment = AsyncMock()
    monkeypatch.setattr(service, "create_assignment", assignment)
    history = AsyncMock()
    monkeypatch.setattr(service, "history", history)
    db = AsyncMock()

    await service.review(
        db, reviewer, get_settings(), row.id, "REJECTED", "Does not qualify"
    )

    assert row.status == "REJECTED"
    assert row.review_comment == "Does not qualify"
    assignment.assert_not_awaited()
    history.assert_awaited_once()
    db.commit.assert_awaited_once()
