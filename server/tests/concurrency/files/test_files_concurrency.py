"""Independent PostgreSQL sessions verify file row serialization, not a shared mock transaction."""

import asyncio
import os
import uuid

import pytest
from sqlalchemy import delete
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.modules.files.constants import GENERAL_PRIVATE_DOCUMENT, FileStatus
from app.modules.files.models import File, FileUploadSession
from app.modules.files.policies.access import FileActor
from app.modules.files.schemas.file import UploadCreate
from app.modules.files.services.files import FileService
from app.modules.users.models import User, UserStatus
from tests.support.fake_object_storage import FakeObjectStorage

TEST_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_URL, reason="Requires disposable migrated PostgreSQL"),
]


async def test_concurrent_completion_publishes_only_once():
    assert TEST_URL
    name = make_url(TEST_URL).database or ""
    assert "validation" in name or "test" in name
    engine = create_async_engine(TEST_URL)
    uid = uuid.uuid4()
    actor = FileActor(uid, frozenset({"files.upload", "files.view_own"}))
    settings = get_settings().model_copy(update={"s3_private_bucket": "vmis-private"})
    storage = FakeObjectStorage()
    file_id = None
    try:
        async with AsyncSession(engine, expire_on_commit=False) as db:
            db.add(
                User(
                    id=uid,
                    email=f"concurrent-file-{uid}@example.com",
                    username=f"file-{uid}",
                    password_hash="test-not-for-login",
                    status=UserStatus.ACTIVE,
                )
            )
            await db.commit()
            data = b"%PDF-1.7\nconcurrent\n%%EOF\n"
            response = await FileService(db, settings, storage).create_upload(
                actor,
                UploadCreate(
                    filename="test.pdf",
                    content_type="application/pdf",
                    size_bytes=len(data),
                    purpose=GENERAL_PRIVATE_DOCUMENT,
                ),
            )
            file_id = response.file_id
            upload = await db.get(FileUploadSession, response.upload_session_id)
            storage.put(
                "vmis-private",
                upload.upload_object_key,
                data,
                "application/pdf",
                {"file-id": str(file_id)},
            )

        async def finish():
            async with AsyncSession(engine, expire_on_commit=False) as db:
                file = await FileService(db, settings, storage).complete_upload(
                    actor, response.upload_session_id
                )
                return file.status

        results = await asyncio.gather(finish(), finish())
        assert results == [FileStatus.READY, FileStatus.READY]
        assert storage.copy_count == 1
    finally:
        async with AsyncSession(engine) as db:
            if file_id:
                await db.execute(
                    delete(FileUploadSession).where(
                        FileUploadSession.file_id == file_id
                    )
                )
                await db.execute(delete(File).where(File.id == file_id))
            await db.execute(delete(User).where(User.id == uid))
            await db.commit()
        await engine.dispose()
