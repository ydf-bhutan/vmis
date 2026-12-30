"""Real PostgreSQL and API, with an injected storage Protocol fake. Each test rolls back."""

import uuid

import pytest_asyncio
from sqlalchemy import select

from app.core.config import get_settings
from app.main import app
from app.modules.files.constants import (
    GENERAL_PRIVATE_DOCUMENT,
)
from app.modules.files.models import FileUploadSession
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services.files import FileService
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.repositories.roles import assign_account_role
from tests.support import geography as geography_tests
from tests.support.fake_object_storage import FakeObjectStorage

PDF = b"%PDF-1.7\n1 0 obj <</Type /Catalog>> endobj\n%%EOF\n"

PREFIX = "/api/v1/files"

api = geography_tests.api

pytestmark = geography_tests.pytestmark


@pytest_asyncio.fixture
async def files_api(api):
    db = api[1]
    permissions = {
        row.code: row
        for row in await db.scalars(
            select(Permission).where(
                Permission.code.in_({"personal.use", "files.admin"})
            )
        )
    }
    admin_role = await db.scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    own_role = Role(
        code="TEST_FILE_UPLOADER", name="Test file uploader", is_system_role=False
    )
    db.add(own_role)
    await db.flush()
    from app.modules.users.models import User

    ordinary = await db.scalar(
        select(User).where(User.email == "location-user@example.com")
    )
    admin = await db.scalar(
        select(User).where(User.email == "location-admin@example.com")
    )
    await assign_account_role(db, ordinary.id, own_role)
    for code, row in permissions.items():
        db.add(RolePermission(role_id=admin_role.id, permission_id=row.id))
        if code == "personal.use":
            db.add(RolePermission(role_id=own_role.id, permission_id=row.id))
    await db.commit()
    settings = get_settings().model_copy(update={"s3_private_bucket": "vmis-private"})
    backend = FakeObjectStorage()
    service = FileService(db, settings, backend)
    app.dependency_overrides[get_file_service] = lambda: service
    return api[0], db, backend, service, api[2], api[3], admin.id, ordinary.id


async def initiate(ctx, *, body=PDF, headers=None, force_multipart=False, **kwargs):
    payload = {
        "filename": "test.pdf",
        "content_type": "application/pdf",
        "size_bytes": len(body),
        "purpose": GENERAL_PRIVATE_DOCUMENT,
        **kwargs,
    }
    r = await ctx[0].post(
        PREFIX + ("/multipart/initiate" if force_multipart else "/uploads"),
        json=payload,
        headers=headers or ctx[5],
    )
    assert r.status_code == 201, r.text
    result = r.json()["data"]
    upload = await ctx[1].get(FileUploadSession, uuid.UUID(result["upload_session_id"]))
    return result, upload


def put(ctx, result, upload, body=PDF, *, mime="application/pdf", metadata=None):
    ctx[2].put(
        "vmis-private",
        upload.upload_object_key,
        body,
        mime,
        metadata if metadata is not None else {"file-id": result["file_id"]},
    )


async def complete(ctx, result, headers=None):
    return await ctx[0].post(
        PREFIX + "/uploads/" + result["upload_session_id"] + "/complete",
        headers=headers or ctx[5],
    )
