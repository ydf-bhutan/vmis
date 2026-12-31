import uuid
from datetime import date
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.core.config import Settings
from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.audit.models import AuditOutbox
from app.modules.files.policies.access import FileActor
from app.modules.files.policies.uploads import UploadPolicyRegistry
from app.modules.resources.models import Resource
from app.modules.resources.schemas.resource import (
    ReferenceRead,
    ResourceCreate,
    ResourceUpdate,
)
from app.modules.resources.services import resources as service_module
from app.modules.resources.services.resources import access_label, attach


def payload(**changes):
    return {
        "name": "Volunteer handbook",
        "resource_category_id": uuid.uuid4(),
        "resource_date": date(2026, 10, 11),
        "description": "<p>Guidance</p>",
        "access_all": True,
        "role_ids": [],
        "action": "ACTIVE",
        "attachment_file_ids": [],
        **changes,
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"name": "x" * 201},
        {"unexpected": True},
        {"access_all": True, "role_ids": [uuid.uuid4()]},
        {"access_all": False, "role_ids": []},
        {"is_public": True, "access_all": False, "role_ids": [uuid.uuid4()]},
        {
            "access_all": False,
            "role_ids": [uuid.UUID("b0c15ca9-0fd0-4e99-aa10-0ee202cd24e7")] * 2,
        },
        {
            "attachment_file_ids": [uuid.UUID("b0c15ca9-0fd0-4e99-aa10-0ee202cd24e7")]
            * 21
        },
    ],
)
def test_invalid_resource_create_contract(changes):
    with pytest.raises(ValidationError):
        ResourceCreate(**payload(**changes))


def test_resource_contract_trims_name_and_accepts_draft():
    value = ResourceCreate(**payload(name="  Handbook  ", action="DRAFT"))
    assert value.name == "Handbook" and value.action == "DRAFT"
    assert value.is_public is False


def test_access_labels_distinguish_everyone_admin_and_roles():
    row = cast(Resource, SimpleNamespace(access_all=True, is_public=False))
    assert access_label(row, []) == "Everyone"
    row.is_public = True
    assert access_label(row, []) == "Public"
    row.is_public = False
    row.access_all = False
    admin = ReferenceRead(id=uuid.uuid4(), code="ADMIN", name="Administrator")
    volunteer = ReferenceRead(id=uuid.uuid4(), code="VOLUNTEER", name="Volunteer")
    assert access_label(row, [admin]) == "Admin Only"
    assert access_label(row, [volunteer]) == "Volunteer"


def test_resource_rich_text_keeps_supported_subscript_and_strikethrough():
    assert sanitize_html("<p>H<sub>2</sub>O <strike>old</strike></p>") == (
        "<p>H<sub>2</sub>O <strike>old</strike></p>"
    )


def test_resource_upload_policy_is_private_for_supported_document_formats():
    policy = UploadPolicyRegistry(Settings()).get("RESOURCE_ATTACHMENT")
    assert policy.max_size_bytes <= 10 * 1024**2
    assert policy.allowed_mime_types == {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    }


@pytest.mark.parametrize("schema", [ResourceCreate, ResourceUpdate])
def test_resource_rejects_pdf_and_video_together(schema):
    data = payload(
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        attachment_file_ids=[uuid.uuid4()],
    )
    if schema is ResourceUpdate:
        data.pop("action")
    with pytest.raises(ValidationError, match="Choose one material format"):
        schema(**data)


@pytest.mark.asyncio
async def test_video_resource_rejects_attachment_before_promoting_file():
    service = SimpleNamespace(promote_file=AsyncMock())
    resource = SimpleNamespace(youtube_video_id="dQw4w9WgXcQ")
    with pytest.raises(HTTPException) as error:
        await attach(service, SimpleNamespace(), resource, uuid.uuid4())
    assert error.value.status_code == 422
    service.promote_file.assert_not_called()


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "http://example.com",
        "https://user:pass@example.com",
        "https://example.com\\@evil.test",
    ],
)
def test_learning_platform_rejects_unsafe_urls(url):
    with pytest.raises(ValidationError):
        ResourceCreate(**payload(learning_platform_url=url))


def test_learning_platform_rejects_mixed_materials():
    with pytest.raises(ValidationError):
        ResourceCreate(
            **payload(
                learning_platform_url="https://example.com",
                attachment_file_ids=[uuid.uuid4()],
            )
        )
    with pytest.raises(ValidationError):
        ResourceCreate(
            **payload(
                learning_platform_url="https://example.com",
                youtube_url="https://youtu.be/dQw4w9WgXcQ",
            )
        )


@pytest.mark.asyncio
async def test_delete_checks_permission_and_records_audit(monkeypatch):
    identifier = uuid.uuid4()
    actor = FileActor(uuid.uuid4(), frozenset({"resources.delete"}))
    row = SimpleNamespace(id=identifier, status="ACTIVE", deleted_at=None)
    database = AsyncMock()
    database.add = Mock()
    database.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    database.scalars.return_value = []
    retrieve = AsyncMock(return_value=row)
    monkeypatch.setattr(service_module, "retrieve", retrieve)
    files = SimpleNamespace(db=database)

    with pytest.raises(HTTPException) as error:
        await service_module.remove(
            files, FileActor(actor.user_id, frozenset()), identifier
        )
    assert error.value.status_code == 403
    retrieve.assert_not_called()

    await service_module.remove(files, actor, identifier)
    retrieve.assert_awaited_once_with(database, identifier, lock=True)
    assert row.deleted_at is not None and row.deleted_by_user_id == actor.user_id
    audit = database.add.call_args.args[0]
    assert isinstance(audit, AuditOutbox)
    assert audit.payload["action"] == "resource_deleted"
    database.commit.assert_awaited_once()
