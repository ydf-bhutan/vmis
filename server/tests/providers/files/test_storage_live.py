"""Explicit live RustFS test; creates/deletes ONLY an integration-tests/<UUID>/ prefix."""

import hashlib
import os
import uuid
from io import BytesIO
from urllib.parse import urlsplit, urlunsplit

import httpx
import pytest
from PIL import Image

from app.core.config import get_settings
from app.integrations.object_storage.exceptions import ObjectNotFound
from app.integrations.object_storage.s3 import S3ObjectStorageBackend
from app.modules.files.models import File, FileUploadSession
from app.modules.files.policies.uploads import UploadPolicyRegistry
from app.modules.files.services.scanning import UnconfiguredScanner
from app.modules.files.services.verification import verify_object

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        os.environ.get("RUN_STORAGE_INTEGRATION_TESTS", "").lower() != "true",
        reason="Explicitly enable live storage integration tests",
    ),
]


@pytest.mark.parametrize(
    "image_format,mime", [("PNG", "image/png"), ("JPEG", "image/jpeg")]
)
async def test_avatar_verification_and_inline_download_against_configured_rustfs(
    image_format, mime
):
    """Exercise real provider metadata, publication and display without changing accounts."""
    settings = get_settings()
    if not settings.storage_enabled or not settings.s3_private_bucket:
        pytest.fail("Enable and configure private storage before live tests")
    backend = S3ObjectStorageBackend(settings)
    prefix = f"integration-tests/{uuid.uuid4()}/"
    stage, final = prefix + "avatar-stage", prefix + "avatar-published"
    buffer = BytesIO()
    Image.new("RGB", (32, 24), "#cf4215").save(buffer, image_format)
    body = buffer.getvalue()
    file_id = uuid.uuid4()
    file = File(
        id=file_id,
        bucket=settings.s3_private_bucket,
        object_key=final,
        original_filename="photo.png" if image_format == "PNG" else "photo.jpg",
        mime_type=mime,
        purpose="USER_AVATAR",
    )
    upload = FileUploadSession(
        expected_size_bytes=len(body),
        expected_mime_type=mime,
        expected_checksum_sha256=hashlib.sha256(body).hexdigest(),
    )
    policy = UploadPolicyRegistry(settings).get("USER_AVATAR")
    metadata = {"file-id": str(file_id)}
    try:
        async with httpx.AsyncClient(
            timeout=60, follow_redirects=False, trust_env=False
        ) as client:
            url = await backend.generate_presigned_put_url(
                file.bucket, stage, mime, metadata, 300
            )
            headers = {"Content-Type": mime, "x-amz-meta-file-id": str(file_id)}
            if settings.s3_server_side_encryption:
                headers["x-amz-server-side-encryption"] = (
                    settings.s3_server_side_encryption
                )
            response = await client.put(url, content=body, headers=headers)
            assert response.status_code == 200, "Avatar PUT failed; signed URL omitted"
            staged = await verify_object(
                backend, file, upload, stage, policy, settings, UnconfiguredScanner()
            )
            assert staged.info.metadata == metadata
            await backend.copy_object(file.bucket, stage, final, etag=staged.info.etag)
            published = await verify_object(
                backend, file, upload, final, policy, settings, UnconfiguredScanner()
            )
            assert file.attributes == {
                "avatar_validated": True,
                "width": 32,
                "height": 24,
            }
            assert published.checksum == hashlib.sha256(body).hexdigest()
            url = await backend.generate_presigned_get_url(
                file.bucket,
                final,
                'inline; filename="photo"',
                300,
                version_id=published.info.version_id,
                response_content_type=mime,
            )
            response = await client.get(url)
            assert response.status_code == 200, "Avatar GET failed; signed URL omitted"
            assert response.content == body
            assert response.headers.get("content-type", "").startswith(mime)
            assert response.headers.get("content-disposition", "").startswith("inline")
    finally:
        try:
            for key in (stage, final):
                assert key.startswith(prefix)
                try:
                    info = await backend.head_object(file.bucket, key)
                except ObjectNotFound:
                    continue
                await backend.delete_object(
                    file.bucket, key, version_id=info.version_id
                )
        finally:
            await backend.close()


async def test_exact_operations_against_configured_rustfs():
    settings = get_settings()
    if not settings.storage_enabled:
        pytest.fail("Enable and configure storage before live tests")
    backend = S3ObjectStorageBackend(settings)
    bucket = settings.s3_private_bucket
    assert bucket
    prefix = f"integration-tests/{uuid.uuid4()}/"
    stage, final, multipart_key, abort_key = [
        prefix + name for name in ("single", "published", "multipart", "abort")
    ]
    created_uploads = []
    body = b"%PDF-1.7\nLive SDK compatibility test\n%%EOF\n"
    metadata = {"file-id": str(uuid.uuid4())}

    async def require_status(response, expected, operation):
        if response.status_code != expected:
            raise AssertionError(
                f"{operation} returned HTTP {response.status_code}; signed URL omitted"
            )

    try:
        await backend.health_check(bucket)
        async with httpx.AsyncClient(
            timeout=60, follow_redirects=False, trust_env=False
        ) as client:
            url = await backend.generate_presigned_put_url(
                bucket, stage, "application/pdf", metadata, 300
            )
            headers = {
                "Content-Type": "application/pdf",
                "x-amz-meta-file-id": metadata["file-id"],
            }
            if settings.s3_server_side_encryption:
                headers["x-amz-server-side-encryption"] = (
                    settings.s3_server_side_encryption
                )
            await require_status(
                await client.put(url, content=body, headers=headers),
                200,
                "presigned PUT",
            )
            info = await backend.head_object(bucket, stage)
            assert info.size_bytes == len(body) and info.metadata == metadata
            assert (
                await backend.get_object_range(bucket, stage, 8, etag=info.etag)
                == body[:8]
            )
            assert (
                await backend.checksum_sha256(
                    bucket, stage, etag=info.etag, max_bytes=1024
                )
                == hashlib.sha256(body).hexdigest()
            )
            await backend.copy_object(bucket, stage, final, etag=info.etag)
            url = await backend.generate_presigned_get_url(
                bucket, final, 'attachment; filename="test.pdf"', 300
            )
            response = await client.get(url)
            await require_status(response, 200, "presigned GET")
            assert response.content == body
            assert response.headers.get("content-type", "").startswith(
                "application/octet-stream"
            )
            assert response.headers.get("content-disposition", "").startswith(
                "attachment"
            )
            parsed = urlsplit(url)
            unsigned = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
            anonymous = await client.get(unsigned)
            if anonymous.status_code not in {401, 403, 404}:
                raise AssertionError(
                    "Test object was anonymously accessible; configure a private bucket"
                )
            await backend.delete_object(bucket, stage, version_id=info.version_id)
            uid = await backend.initiate_multipart_upload(
                bucket, multipart_key, "application/pdf", metadata
            )
            created_uploads.append((multipart_key, uid))
            first = body + b"\0" * (settings.multipart_part_size_bytes - len(body))
            for number, content in enumerate((first, b"end"), 1):
                url = await backend.generate_presigned_upload_part_url(
                    bucket, multipart_key, uid, number, 300
                )
                response = await client.put(url, content=content)
                await require_status(response, 200, "presigned UploadPart")
                assert response.headers.get("etag")
            parts = await backend.list_multipart_parts(bucket, multipart_key, uid)
            assert len(parts) == 2 and parts[0].size_bytes == len(first)
            await backend.complete_multipart_upload(bucket, multipart_key, uid, parts)
            info = await backend.head_object(bucket, multipart_key)
            assert info.size_bytes == len(first) + 3
            await backend.delete_object(
                bucket, multipart_key, version_id=info.version_id
            )
            uid = await backend.initiate_multipart_upload(
                bucket, abort_key, "application/pdf", metadata
            )
            created_uploads.append((abort_key, uid))
            listed = await backend.list_multipart_uploads(bucket, prefix, limit=100)
            assert any(p.upload_id == uid for p in listed)
            await backend.abort_multipart_upload(bucket, abort_key, uid)
    finally:
        for key, uid in created_uploads:
            await backend.abort_multipart_upload(bucket, key, uid)
        for key in (stage, final, multipart_key, abort_key):
            assert key.startswith(prefix)
            await backend.delete_object(bucket, key)
        await backend.close()
