"""Unit tests for volunteer consent transitions and ownership rules."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.repositories import memberships as memberships_repo
from app.modules.organizations.repositories import organizations as organizations_repo
from app.modules.volunteers.schemas.consent import ConsentCreate, ConsentUpdate
from app.modules.volunteers.services import consents


def actor(
    *roles: str, permissions: tuple[str, ...] = (), enrolled: bool = False
) -> WorkflowActor:
    return WorkflowActor(
        uuid.uuid4(), frozenset(permissions), frozenset(roles), True, enrolled
    )


def consent(*, status: str = "PENDING", user_id: uuid.UUID | None = None):
    return SimpleNamespace(
        id=uuid.uuid4(),
        volunteer_user_id=user_id or uuid.uuid4(),
        organization_id=None,
        document_file_id=uuid.uuid4(),
        status=status,
        guardian_name="Guardian",
        guardian_email=None,
        submitted_at=datetime.now(UTC),
        reviewed_by_user_id=None,
        reviewed_at=None,
        review_comment=None,
    )


def db_stub():
    db = AsyncMock()

    def add(row):
        # SQLAlchemy's Python-side mapped defaults are normally assigned at flush.
        if hasattr(row, "volunteer_user_id"):
            row.id = uuid.uuid4()
            row.status = "PENDING"

    db.add = Mock(side_effect=add)
    db.scalars.return_value = []
    return db


@pytest.mark.asyncio
async def test_submit_creates_consent_for_volunteer_without_membership(monkeypatch):
    user = uuid.uuid4()
    volunteer = actor("USER", enrolled=True)
    volunteer = WorkflowActor(user, volunteer.permissions, volunteer.roles, True, True)
    db = db_stub()
    files = SimpleNamespace(promote_file=AsyncMock())
    monkeypatch.setattr(consents.repo, "current_consent", AsyncMock(return_value=None))
    monkeypatch.setattr(
        memberships_repo, "primary_membership", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(consents, "lock_users", AsyncMock())
    monkeypatch.setattr(consents, "history", AsyncMock())
    data = ConsentCreate(
        guardian_name="Guardian",
        guardian_relationship="Parent",
        guardian_phone="+97517123456",
        document_file_id=uuid.uuid4(),
    )

    result = await consents.submit(db, volunteer, data, files)

    assert result.volunteer_user_id == user
    assert result.organization_id is None
    assert result.status == "PENDING"
    files.promote_file.assert_awaited_once()
    consents.history.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_submit_rejects_existing_non_rejected_consent(monkeypatch):
    db = db_stub()
    current = consent(status="PENDING")
    volunteer = actor("USER", enrolled=True)
    monkeypatch.setattr(
        consents.repo, "current_consent", AsyncMock(return_value=current)
    )
    monkeypatch.setattr(consents, "lock_users", AsyncMock())
    files = SimpleNamespace(promote_file=AsyncMock())
    data = ConsentCreate(
        guardian_name="Guardian",
        guardian_relationship="Parent",
        guardian_phone="+97517123456",
        document_file_id=uuid.uuid4(),
    )

    with pytest.raises(HTTPException) as error:
        await consents.submit(db, volunteer, data, files)

    assert error.value.status_code == 409
    files.promote_file.assert_not_awaited()
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["PENDING", "VERIFIED", "REJECTED"])
async def test_edit_is_restricted_to_revision_required_consent(monkeypatch, status):
    db = db_stub()
    row = consent(status=status)
    volunteer = actor("USER", enrolled=True)
    monkeypatch.setattr(consents, "lock_users", AsyncMock())
    monkeypatch.setattr(consents, "owned_current", AsyncMock(return_value=row))

    with pytest.raises(HTTPException) as error:
        await consents.edit(
            db, volunteer, ConsentUpdate(guardian_name="Updated"), SimpleNamespace()
        )

    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_edit_updates_revision_and_promotes_replacement_document(monkeypatch):
    db = db_stub()
    row = consent(status="REVISION_REQUIRED")
    volunteer = actor("USER", enrolled=True)
    files = SimpleNamespace(promote_file=AsyncMock())
    monkeypatch.setattr(consents, "lock_users", AsyncMock())
    monkeypatch.setattr(consents, "owned_current", AsyncMock(return_value=row))
    monkeypatch.setattr(consents, "history", AsyncMock())
    document_id = uuid.uuid4()

    result = await consents.edit(
        db,
        volunteer,
        ConsentUpdate(guardian_name="Updated", document_file_id=document_id),
        files,
    )

    assert result.guardian_name == "Updated"
    files.promote_file.assert_awaited_once()
    consents.history.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_resubmit_transitions_revision_to_pending_and_clears_review(monkeypatch):
    db = db_stub()
    row = consent(status="REVISION_REQUIRED")
    row.reviewed_by_user_id = uuid.uuid4()
    row.reviewed_at = datetime.now(UTC)
    row.review_comment = "Please correct"
    volunteer = actor("USER", enrolled=True)
    monkeypatch.setattr(consents, "lock_users", AsyncMock())
    monkeypatch.setattr(consents, "owned_current", AsyncMock(return_value=row))
    monkeypatch.setattr(consents, "history", AsyncMock())

    result = await consents.resubmit(db, volunteer)

    assert result.status == "PENDING"
    assert (
        result.reviewed_by_user_id
        is result.reviewed_at
        is result.review_comment
        is None
    )
    consents.history.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_resubmit_rejects_invalid_state(monkeypatch):
    db = db_stub()
    monkeypatch.setattr(consents, "lock_users", AsyncMock())
    monkeypatch.setattr(
        consents, "owned_current", AsyncMock(return_value=consent(status="PENDING"))
    )

    with pytest.raises(HTTPException) as error:
        await consents.resubmit(db, actor("USER", enrolled=True))

    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "target,expected_action,comment",
    [
        ("VERIFIED", "VERIFIED", None),
        ("REVISION_REQUIRED", "REVISION_REQUESTED", "Correct the document"),
        ("REJECTED", "REJECTED", "Invalid document"),
    ],
)
async def test_review_records_allowed_transition(
    monkeypatch, target, expected_action, comment
):
    db = db_stub()
    row = consent(status="PENDING")
    reviewer = actor(permissions=(f"volunteers.consents.{target.lower()}",))
    settings = SimpleNamespace()
    monkeypatch.setattr(organizations_repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(consents, "lock_users", AsyncMock())
    monkeypatch.setattr(consents, "require_consent_scope", AsyncMock())
    history = AsyncMock()
    monkeypatch.setattr(consents, "history", history)

    result = await consents.review(db, reviewer, settings, row.id, target, comment)

    assert result.status == target
    assert result.reviewed_by_user_id == reviewer.user_id
    history.assert_awaited_once()
    assert history.await_args.args[3] == expected_action
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_review_requires_reason_for_rejection(monkeypatch):
    db = db_stub()
    row = consent(status="PENDING")
    monkeypatch.setattr(organizations_repo, "get", AsyncMock(return_value=row))
    monkeypatch.setattr(consents, "lock_users", AsyncMock())
    monkeypatch.setattr(consents, "require_consent_scope", AsyncMock())

    with pytest.raises(HTTPException) as error:
        await consents.review(
            db,
            actor(permissions=("volunteers.consents.reject",)),
            SimpleNamespace(),
            row.id,
            "REJECTED",
            "  ",
        )

    assert error.value.status_code == 422
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("preview", [False, True])
async def test_owner_document_preview_keeps_exact_consent_authorization(
    monkeypatch, preview
):
    from app.modules.volunteers.routers import own

    row = consent()
    viewer = actor("USER", enrolled=True)
    db = db_stub()
    owned = AsyncMock(return_value=row)
    monkeypatch.setattr(own.consents, "owned_current", owned)
    files = SimpleNamespace(
        create_domain_download_url=AsyncMock(
            return_value={"download_url": "https://storage.example.test/consent.pdf"}
        )
    )
    await own.document(preview=preview, actor=viewer, db=db, files=files)
    owned.assert_awaited_once_with(db, viewer)
    options = files.create_domain_download_url.call_args.kwargs
    assert options["actor"] == viewer
    assert options["preview"] is preview
    assert await options["authorize"](SimpleNamespace(id=row.document_file_id))
    assert not await options["authorize"](SimpleNamespace(id=uuid.uuid4()))


@pytest.mark.asyncio
async def test_owner_document_preview_cannot_bypass_missing_consent(monkeypatch):
    from app.modules.volunteers.routers import own

    monkeypatch.setattr(
        own.consents,
        "owned_current",
        AsyncMock(side_effect=HTTPException(404, "Consent not found")),
    )
    files = SimpleNamespace(create_domain_download_url=AsyncMock())
    with pytest.raises(HTTPException):
        await own.document(
            preview=True, actor=actor("USER", enrolled=True), db=db_stub(), files=files
        )
    files.create_domain_download_url.assert_not_awaited()
