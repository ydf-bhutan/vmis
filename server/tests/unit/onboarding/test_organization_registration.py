"""Organization proposal ownership, duplication, and review rules."""

import uuid
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.schemas.registration import (
    OrganizationRequestApprove,
    OrganizationRequestCreate,
    OrganizationRequestUpdate,
)
from app.modules.organizations.services import registration as service


def actor(*permissions):
    return WorkflowActor(
        uuid.uuid4(),
        frozenset({"profile.read", "profile.update", *permissions}),
        frozenset(),
        False,
    )


def proposal(owner_id=None, **changes):
    row = SimpleNamespace(
        id=uuid.uuid4(),
        applicant_user_id=owner_id or uuid.uuid4(),
        status="PENDING",
        organization_name="YDF Group",
        organization_type_id=uuid.uuid4(),
        location_id=uuid.uuid4(),
        country_id=uuid.uuid4(),
        registration_number=None,
        registration_status="NOT_REGISTERED",
        registration_certificate_file_id=None,
        registration_exemption_reason=None,
        year_of_establishment=None,
        acronym=None,
        website_url=None,
        vision=None,
        mission=None,
        logo_file_id=None,
        email=None,
        phone=None,
        address_text=None,
        supporting_file_id=None,
        approved_organization_id=None,
    )
    for name, value in changes.items():
        setattr(row, name, value)
    return row


@pytest.mark.asyncio
async def test_request_detail_includes_ordered_actions():
    stamp = service.now()
    row = proposal()
    row.created_at = row.updated_at = row.submitted_at = stamp
    row.reviewed_by_user_id = row.reviewed_at = row.review_comment = None
    action = SimpleNamespace(
        id=uuid.uuid4(),
        action="SUBMITTED",
        actor_user_id=row.applicant_user_id,
        comment=None,
        created_at=stamp,
    )
    db = AsyncMock()
    db.scalars.return_value.all = Mock(return_value=[action])

    result = await service.detail(db, row)

    assert result.actions[0].action == "SUBMITTED"
    assert "ORDER BY" in str(db.scalars.call_args.args[0])


@pytest.mark.asyncio
async def test_history_emits_only_safe_identifiers_and_review_hint(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    applicant = actor()
    row = proposal(
        applicant.user_id,
        supporting_file_id=uuid.uuid4(),
        approved_organization_id=uuid.uuid4(),
    )
    emit = AsyncMock()
    monkeypatch.setattr(service, "emit", emit)

    await service.history(db, applicant, row, "SUBMITTED", previous="REVISION_REQUIRED")

    action = db.add.call_args_list[0].args[0]
    assert action.snapshot["supporting_file_id"] == str(row.supporting_file_id)
    assert "organization_name" not in action.snapshot
    assert db.add.call_count == 2
    assert emit.await_args.kwargs["data"]["approved_organization_id"] == str(
        row.approved_organization_id
    )


@pytest.mark.asyncio
async def test_review_history_does_not_queue_another_review_hint(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    applicant = actor()
    row = proposal(applicant.user_id)
    monkeypatch.setattr(service, "emit", AsyncMock())

    await service.history(db, applicant, row, "APPROVED", previous="PENDING")

    db.add.assert_called_once()


@pytest.mark.asyncio
async def test_registration_certificate_is_promoted_only_when_present():
    files = AsyncMock()
    applicant = actor()
    files.promote_file.return_value = SimpleNamespace(
        detected_mime_type="application/pdf", size_bytes=100
    )
    await service.attach_certificate(files, applicant, None)
    files.promote_file.assert_not_awaited()
    file_id = uuid.uuid4()
    await service.attach_certificate(files, applicant, file_id)
    files.promote_file.assert_awaited_once_with(
        applicant, file_id, allowed_purposes={"ORGANIZATION_REGISTRATION_CERTIFICATE"}
    )


@pytest.mark.asyncio
async def test_owner_lookup_hides_other_users_proposal(monkeypatch):
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=proposal()))
    with pytest.raises(HTTPException) as error:
        await service.owned(AsyncMock(), actor(), uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_owner_lookup_returns_own_proposal(monkeypatch):
    applicant = actor()
    row = proposal(applicant.user_id)
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    assert await service.owned(AsyncMock(), applicant, row.id, lock=True) is row


@pytest.mark.asyncio
async def test_submit_rejects_matching_organization_without_writing(monkeypatch):
    db = AsyncMock()
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(
        service, "validate_fields", AsyncMock(return_value=uuid.uuid4())
    )
    monkeypatch.setattr(service.repo, "duplicate", AsyncMock(return_value=proposal()))
    data = OrganizationRequestCreate(
        registration_status="NOT_REGISTERED",
        organization_name="YDF Group",
        organization_type_id=uuid.uuid4(),
    )
    with pytest.raises(HTTPException) as error:
        await service.submit(db, actor(), data, AsyncMock())
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_submit_records_proposal_after_validating_target(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    applicant = actor()
    country_id = uuid.uuid4()
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "validate_fields", AsyncMock(return_value=country_id))
    monkeypatch.setattr(service.repo, "duplicate", AsyncMock(return_value=None))
    attach = AsyncMock()
    history = AsyncMock()
    monkeypatch.setattr(service, "attach_certificate", attach)
    monkeypatch.setattr(service, "history", history)
    data = OrganizationRequestCreate(
        registration_status="NOT_REGISTERED",
        organization_name="YDF Group",
        organization_type_id=uuid.uuid4(),
        email="contact@example.com",
    )

    row = await service.submit(db, applicant, data, AsyncMock())

    assert row.applicant_user_id == applicant.user_id
    assert row.country_id == country_id
    assert row.email == "contact@example.com"
    history.assert_awaited_once_with(db, applicant, row, "SUBMITTED")
    attach.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_submit_without_email_still_creates_proposal(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "validate_fields", AsyncMock(return_value=None))
    monkeypatch.setattr(service.repo, "duplicate", AsyncMock(return_value=None))
    monkeypatch.setattr(service, "attach_certificate", AsyncMock())
    monkeypatch.setattr(service, "history", AsyncMock())
    data = OrganizationRequestCreate(
        registration_status="NOT_REGISTERED",
        organization_name="YDF Group",
        organization_type_id=uuid.uuid4(),
    )
    assert (await service.submit(db, actor(), data, AsyncMock())).email is None


@pytest.mark.asyncio
async def test_only_revision_required_proposal_can_be_edited(monkeypatch):
    db = AsyncMock()
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "owned", AsyncMock(return_value=proposal()))
    with pytest.raises(HTTPException) as error:
        await service.edit(
            db,
            actor(),
            uuid.uuid4(),
            OrganizationRequestUpdate(organization_name="Updated"),
            AsyncMock(),
        )
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_location_edit_revalidates_country(monkeypatch):
    db = AsyncMock()
    db.no_autoflush = nullcontext()
    applicant = actor()
    row = proposal(applicant.user_id, status="REVISION_REQUIRED")
    new_location, resolved_country = uuid.uuid4(), uuid.uuid4()
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "owned", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "attach_certificate", AsyncMock())
    monkeypatch.setattr(service, "history", AsyncMock())
    validate = AsyncMock(return_value=resolved_country)
    monkeypatch.setattr(service, "validate_fields", validate)

    await service.edit(
        db,
        applicant,
        row.id,
        OrganizationRequestUpdate(location_id=new_location),
        AsyncMock(),
    )

    assert row.location_id == new_location
    assert row.country_id == resolved_country
    validate.assert_awaited_once_with(db, row.organization_type_id, new_location, None)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_name_edit_preserves_existing_country(monkeypatch):
    db = AsyncMock()
    db.no_autoflush = nullcontext()
    applicant = actor()
    row = proposal(applicant.user_id, status="REVISION_REQUIRED")
    original_country = row.country_id
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "owned", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "attach_certificate", AsyncMock())
    monkeypatch.setattr(service, "history", AsyncMock())
    validate = AsyncMock(return_value=original_country)
    monkeypatch.setattr(service, "validate_fields", validate)

    await service.edit(
        db,
        applicant,
        row.id,
        OrganizationRequestUpdate(organization_name="Updated"),
        AsyncMock(),
    )

    assert row.organization_name == "Updated"
    validate.assert_awaited_once_with(
        db, row.organization_type_id, row.location_id, original_country
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action,status", [("RESUBMITTED", "PENDING"), ("CANCELLED", "CANCELLED")]
)
async def test_owner_can_resubmit_or_cancel_revision(monkeypatch, action, status):
    db = AsyncMock()
    applicant = actor()
    row = proposal(
        applicant.user_id,
        status="REVISION_REQUIRED",
        reviewed_by_user_id=uuid.uuid4(),
        reviewed_at=service.now(),
        review_comment="Please revise",
    )
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "owned", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "validate_fields", AsyncMock())
    history = AsyncMock()
    monkeypatch.setattr(service, "history", history)

    await service.owner_action(db, applicant, row.id, action)

    assert row.status == status
    if action == "RESUBMITTED":
        assert row.reviewed_by_user_id is None
        assert row.review_comment is None
    history.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_reviewer_cannot_resolve_nonpending_proposal(monkeypatch):
    db = AsyncMock()
    reviewer = actor("organizations.requests.reject")
    row = proposal(status="CANCELLED")
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "review_scope", AsyncMock())
    with pytest.raises(HTTPException) as error:
        await service.review(
            db, reviewer, get_settings(), row.id, "REJECTED", "Invalid request"
        )
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_duplicate_approval_requires_explicit_matching_resolution(monkeypatch):
    db = AsyncMock()
    reviewer = actor("organizations.requests.approve")
    row = proposal()
    duplicate = SimpleNamespace(id=uuid.uuid4())
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "review_scope", AsyncMock())
    monkeypatch.setattr(service, "validate_fields", AsyncMock())
    monkeypatch.setattr(service.repo, "duplicate", AsyncMock(return_value=duplicate))
    with pytest.raises(HTTPException) as error:
        await service.review(db, reviewer, get_settings(), row.id, "APPROVED", None)
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_explicit_resolution_must_match_detected_duplicate(monkeypatch):
    db = AsyncMock()
    reviewer = actor("organizations.requests.approve")
    row = proposal()
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "review_scope", AsyncMock())
    monkeypatch.setattr(service, "validate_fields", AsyncMock())
    monkeypatch.setattr(
        service.repo,
        "duplicate",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    chosen = SimpleNamespace(id=uuid.uuid4())
    monkeypatch.setattr(service, "active_organization", AsyncMock(return_value=chosen))
    with pytest.raises(HTTPException) as error:
        await service.review(
            db,
            reviewer,
            get_settings(),
            row.id,
            "APPROVED",
            None,
            OrganizationRequestApprove(existing_organization_id=chosen.id),
        )
    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_approval_creates_official_org_and_resolves_linked_applications(
    monkeypatch,
):
    db = AsyncMock()
    db.add = Mock()
    reviewer = actor("organizations.requests.approve")
    row = proposal()
    organization_id = uuid.uuid4()
    linked = SimpleNamespace(id=uuid.uuid4(), organization_id=None)
    db.scalars.return_value.all = Mock(return_value=[linked])
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "review_scope", AsyncMock())
    monkeypatch.setattr(service, "validate_fields", AsyncMock())
    monkeypatch.setattr(service.repo, "duplicate", AsyncMock(return_value=None))
    monkeypatch.setattr(
        service,
        "Organization",
        lambda **values: SimpleNamespace(id=organization_id, status="ACTIVE", **values),
    )
    monkeypatch.setattr(service, "emit", AsyncMock())
    monkeypatch.setattr(service, "history", AsyncMock())

    await service.review(db, reviewer, get_settings(), row.id, "APPROVED", None)

    assert row.approved_organization_id == organization_id
    assert linked.organization_id == organization_id
    assert db.add.call_count == 2
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_reviewer_can_reject_pending_proposal_with_reason(monkeypatch):
    db = AsyncMock()
    reviewer = actor("organizations.requests.reject")
    row = proposal()
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "review_scope", AsyncMock())
    history = AsyncMock()
    monkeypatch.setattr(service, "history", history)

    await service.review(
        db, reviewer, get_settings(), row.id, "REJECTED", "Invalid details"
    )

    assert row.status == "REJECTED"
    assert row.review_comment == "Invalid details"
    history.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_matching_resolution_reuses_canonical_organization(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    db.scalars.return_value.all = Mock(return_value=[])
    reviewer = actor("organizations.requests.approve")
    row = proposal()
    canonical = SimpleNamespace(id=uuid.uuid4())
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(service, "lock_users", AsyncMock())
    monkeypatch.setattr(service, "review_scope", AsyncMock())
    monkeypatch.setattr(service, "validate_fields", AsyncMock())
    monkeypatch.setattr(service.repo, "duplicate", AsyncMock(return_value=canonical))
    monkeypatch.setattr(
        service, "active_organization", AsyncMock(return_value=canonical)
    )
    monkeypatch.setattr(service, "history", AsyncMock())

    result = await service.review(
        db,
        reviewer,
        get_settings(),
        row.id,
        "APPROVED",
        None,
        OrganizationRequestApprove(existing_organization_id=canonical.id),
    )

    assert result.status == "APPROVED"
    assert result.approved_organization_id == canonical.id
    db.commit.assert_awaited_once()
