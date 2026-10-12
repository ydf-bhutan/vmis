import uuid
from datetime import date
from types import SimpleNamespace
from typing import cast

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.files.policies import UploadPolicyRegistry
from app.modules.resources.models import Resource
from app.modules.resources.schemas import ReferenceRead, ResourceCreate
from app.modules.resources.services.resources import access_label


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


def test_access_labels_distinguish_everyone_admin_and_roles():
    row = cast(Resource, SimpleNamespace(access_all=True))
    assert access_label(row, []) == "Everyone"
    row.access_all = False
    admin = ReferenceRead(id=uuid.uuid4(), code="ADMIN", name="Administrator")
    volunteer = ReferenceRead(id=uuid.uuid4(), code="VOLUNTEER", name="Volunteer")
    assert access_label(row, [admin]) == "Admin Only"
    assert access_label(row, [volunteer]) == "Volunteer"


def test_resource_rich_text_keeps_supported_subscript_and_strikethrough():
    assert sanitize_html("<p>H<sub>2</sub>O <strike>old</strike></p>") == (
        "<p>H<sub>2</sub>O <strike>old</strike></p>"
    )


def test_resource_upload_policy_is_private_document_and_media_only():
    policy = UploadPolicyRegistry(Settings()).get("RESOURCE_ATTACHMENT")
    assert policy.max_size_bytes <= 10 * 1024**2
    assert {
        "application/pdf",
        "audio/mpeg",
        "audio/mp4",
        "audio/ogg",
        "video/mp4",
        "video/quicktime",
        "video/webm",
    } == policy.allowed_mime_types
