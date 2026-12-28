"""Owner-only retained testimonial deletion and terminal-state checks."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.testimonials.schemas import TestimonialStatus as Status
from app.modules.testimonials.services import testimonials as service


def owner(*permissions):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(), False)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status", ["PENDING", "PUBLISHED", "REJECTED", "UNPUBLISHED", "WITHDRAWN"]
)
async def test_deletion_locks_record_and_retains_content_status_and_audit(
    monkeypatch, status
):
    actor = owner("testimonials.delete_own")
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=actor.user_id,
        status=status,
        deleted_at=None,
        deleted_by_user_id=None,
        experience_description="Retained story",
    )
    lookup = AsyncMock(return_value=row)
    monkeypatch.setattr(service, "retrieve", lookup)
    db = AsyncMock()
    db.add = Mock()
    db.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    db.scalars.return_value = []
    await service.remove(db, actor, row.id)
    lookup.assert_awaited_once_with(db, row.id, lock=True)
    assert row.deleted_at is not None
    assert row.deleted_by_user_id == actor.user_id
    assert row.status == status
    assert row.experience_description == "Retained story"
    audit = db.add.call_args.args[0].payload
    assert audit["action"] == "testimonial_deleted"
    assert audit["actor_user_id"] == str(actor.user_id)
    assert audit["entity_id"] == str(row.id)
    assert audit["changes"] == {"status": status}
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_permission_is_checked_before_lookup(monkeypatch):
    lookup = AsyncMock()
    monkeypatch.setattr(service, "retrieve", lookup)
    with pytest.raises(HTTPException) as error:
        await service.remove(
            AsyncMock(), owner("testimonials.withdraw_own"), uuid.uuid4()
        )
    assert error.value.status_code == 403
    lookup.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_rejects_another_owner_and_rolls_back(monkeypatch):
    row = SimpleNamespace(
        id=uuid.uuid4(), submitter_user_id=uuid.uuid4(), deleted_at=None
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    db.add = Mock()
    with pytest.raises(HTTPException) as error:
        await service.remove(db, owner("testimonials.delete_own"), row.id)
    assert error.value.status_code == 404
    assert row.deleted_at is None
    db.add.assert_not_called()
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_repeated_delete_does_not_change_metadata_or_duplicate_audit(monkeypatch):
    actor = owner("testimonials.delete_own")
    stamp = datetime.now(UTC)
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=actor.user_id,
        deleted_at=stamp,
        deleted_by_user_id=actor.user_id,
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    db.add = Mock()
    await service.remove(db, actor, row.id)
    assert row.deleted_at == stamp
    assert row.deleted_by_user_id == actor.user_id
    db.add.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "operation", ["read", "withdraw", "publish", "reject", "unpublish"]
)
async def test_deleted_record_is_hidden_from_owner_and_cannot_be_moderated(
    monkeypatch, operation
):
    actor = owner(
        "testimonials.read_own",
        "testimonials.withdraw_own",
        f"testimonials.{operation}",
    )
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=actor.user_id,
        deleted_at=datetime.now(UTC),
        status="PENDING",
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        if operation == "read":
            await service.retrieve_own(db, actor, row.id)
        elif operation == "withdraw":
            await service.withdraw(db, actor, row.id)
        else:
            target = {
                "publish": Status.PUBLISHED,
                "reject": Status.REJECTED,
                "unpublish": Status.UNPUBLISHED,
            }[operation]
            await service.change_status(db, actor, row.id, target)
    assert error.value.status_code == (
        404 if operation in {"read", "withdraw"} else 409
    )
    db.commit.assert_not_awaited()
