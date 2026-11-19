import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.files.constants import FileStatus
from app.modules.files.services.files import FileService


@pytest.mark.asyncio
@pytest.mark.parametrize("mime", ["application/pdf", "image/png", "image/jpeg"])
async def test_coordinator_document_preview_uses_inline_verified_mime(mime):
    service = FileService.__new__(FileService)
    service.settings = SimpleNamespace(s3_presigned_download_ttl_seconds=300)
    service.policies = SimpleNamespace(
        get=lambda _: SimpleNamespace(download_disposition="attachment")
    )
    file = SimpleNamespace(
        id=uuid.uuid4(),
        status=FileStatus.READY,
        deleted_at=None,
        is_temporary=False,
        expires_at=None,
        bucket="private",
        object_key="doc",
        etag="etag",
        size_bytes=10,
        purpose="COORDINATOR_DOCUMENT",
        detected_mime_type=mime,
        original_filename="document.pdf",
        version_id=None,
    )
    service._storage = SimpleNamespace(
        head_object=AsyncMock(
            return_value=SimpleNamespace(
                etag="etag", size_bytes=10, metadata={"file-id": str(file.id)}
            )
        ),
        generate_presigned_get_url=AsyncMock(
            return_value="https://storage.test/document"
        ),
    )
    await service._download(file, preview=True)
    signed = service._storage.generate_presigned_get_url.call_args
    assert signed.args[2].startswith("inline;")
    assert signed.kwargs["response_content_type"] == mime


@pytest.mark.asyncio
async def test_coordinator_preview_rejects_active_content():
    service = FileService.__new__(FileService)
    service.settings = SimpleNamespace(s3_presigned_download_ttl_seconds=300)
    service.policies = SimpleNamespace(
        get=lambda _: SimpleNamespace(download_disposition="attachment")
    )
    file = SimpleNamespace(
        id=uuid.uuid4(),
        status=FileStatus.READY,
        deleted_at=None,
        is_temporary=False,
        expires_at=None,
        bucket="private",
        object_key="doc",
        etag="etag",
        size_bytes=10,
        purpose="COORDINATOR_DOCUMENT",
        detected_mime_type="text/html",
    )
    service._storage = SimpleNamespace(
        head_object=AsyncMock(
            return_value=SimpleNamespace(
                etag="etag", size_bytes=10, metadata={"file-id": str(file.id)}
            )
        ),
        generate_presigned_get_url=AsyncMock(),
    )
    with pytest.raises(HTTPException) as error:
        await service._download(file, preview=True)
    assert error.value.status_code == 422
    service._storage.generate_presigned_get_url.assert_not_awaited()
