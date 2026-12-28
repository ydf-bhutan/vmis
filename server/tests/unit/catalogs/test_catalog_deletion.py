"""Deletion preserves domain authorization, locking, foreign keys and audit/outbox."""

import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.db.base import Base
from app.db.models import register_models
from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import Organization, OrganizationType
from app.modules.organizations.services import organizations
from app.modules.qualifications.models import Qualification
from app.modules.qualifications.services import qualifications

DOMAINS = [
    (
        qualifications,
        qualifications.delete,
        Qualification,
        "qualifications.delete",
        "qualification",
    ),
    (
        organizations,
        organizations.delete_type,
        OrganizationType,
        "organizations.types.delete",
        "organization_type",
    ),
    (
        organizations,
        organizations.delete,
        Organization,
        "organizations.delete",
        "organization",
    ),
]


def test_organization_foreign_keys_preserve_related_records():
    register_models()
    references = [
        fk
        for table in Base.metadata.tables.values()
        for fk in table.foreign_keys
        if fk.target_fullname == "organizations.id"
    ]
    assert references
    assert all(fk.ondelete == "RESTRICT" for fk in references)


def audit_database():
    db = AsyncMock()
    db.add = Mock()
    db.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    db.scalars.return_value = []
    return db


def actor(*permissions):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(), False)


@pytest.mark.asyncio
@pytest.mark.parametrize("module,remove,model,permission,entity", DOMAINS)
async def test_delete_requires_dedicated_permission_before_data_access(
    module, remove, model, permission, entity
):
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await remove(
            db,
            actor("organizations.types.manage", "qualifications.update"),
            uuid.uuid4(),
        )
    assert error.value.status_code == 403
    db.scalar.assert_not_awaited()
    db.delete.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("module,remove,model,permission,entity", DOMAINS)
async def test_delete_locks_record_and_commits_audit_and_outbox(
    module, remove, model, permission, entity, monkeypatch
):
    db = audit_database()
    row = model(id=uuid.uuid4(), name="Unused catalog entry")
    getter = AsyncMock(return_value=row)
    monkeypatch.setattr(module.repo, "get", getter)
    await remove(db, actor(permission), row.id)
    expected = (
        (db, model, row.id)
        if model in {OrganizationType, Organization}
        else (db, row.id)
    )
    getter.assert_awaited_once_with(*expected, lock=True)
    db.delete.assert_awaited_once_with(row)
    records = [call.args[0] for call in db.add.call_args_list]
    if model in {OrganizationType, Organization}:
        # Migrated domains stage the event for the audit worker.
        staged = [r.payload for r in records if isinstance(r, AuditOutbox)]
        assert [(e["entity_id"], e["action"]) for e in staged] == [
            (str(row.id), "DELETED")
        ]
        assert not any(isinstance(record, AuditLog) for record in records)
    else:
        assert any(
            isinstance(record, AuditLog)
            and record.entity_id == row.id
            and record.action == "DELETED"
            for record in records
        )
    assert any(
        isinstance(record, WorkflowEvent) and record.topic == f"{entity}.DELETED"
        for record in records
    )
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("module,remove,model,permission,entity", DOMAINS)
async def test_missing_record_is_404(
    module, remove, model, permission, entity, monkeypatch
):
    db = AsyncMock()
    monkeypatch.setattr(module.repo, "get", AsyncMock(return_value=None))
    with pytest.raises(HTTPException) as error:
        await remove(db, actor(permission), uuid.uuid4())
    assert error.value.status_code == 404
    db.delete.assert_not_awaited()
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("module,remove,model,permission,entity", DOMAINS)
async def test_reference_conflict_rolls_back_without_emitting_history(
    module, remove, model, permission, entity, monkeypatch
):
    db = audit_database()
    row = model(id=uuid.uuid4(), name="Referenced catalog entry")
    monkeypatch.setattr(module.repo, "get", AsyncMock(return_value=row))
    original = Exception("synthetic foreign-key conflict")
    original.sqlstate = "23503"
    db.flush.side_effect = IntegrityError("DELETE", {}, original)
    with pytest.raises(HTTPException) as error:
        await remove(db, actor(permission), row.id)
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()
    db.add.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("module,remove,model,permission,entity", DOMAINS)
async def test_audit_failure_rolls_back_the_deletion(
    module, remove, model, permission, entity, monkeypatch
):
    db = audit_database()
    row = model(id=uuid.uuid4(), name="Unused catalog entry")
    monkeypatch.setattr(module.repo, "get", AsyncMock(return_value=row))
    db.flush.side_effect = [None, RuntimeError("synthetic audit failure")]
    with pytest.raises(RuntimeError, match="audit failure"):
        await remove(db, actor(permission), row.id)
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()
