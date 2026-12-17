import hashlib
import io
import threading
from urllib.parse import parse_qs, urlsplit

import pytest
from botocore.response import StreamingBody
from botocore.stub import Stubber

from app.integrations.object_storage.base import UploadedPart
from app.integrations.object_storage.exceptions import (
    ObjectChanged,
    ObjectNotFound,
    ObjectStorageUnavailable,
)
from app.integrations.object_storage.s3 import S3ObjectStorageBackend
from tests.support.storage import config


@pytest.fixture
def sdk():
    settings = config(
        storage_enabled=True,
        s3_internal_endpoint_url="http://internal.test:9000",
        s3_public_endpoint_url="https://storage.test",
        s3_private_bucket="vmis-private",
        s3_access_key_id="application-test-key",
        s3_secret_access_key="application-test-secret",
    )
    backend = S3ObjectStorageBackend(settings)
    return backend, Stubber(backend.internal)


@pytest.mark.asyncio
async def test_presign_uses_public_origin_sigv4_and_no_acl(sdk):
    backend, _ = sdk
    url = await backend.generate_presigned_put_url(
        "vmis-private",
        "development/staging/uuid/file",
        "application/pdf",
        {"file-id": "uuid"},
        900,
    )
    parsed = urlsplit(url)
    assert parsed.scheme == "https" and parsed.netloc == "storage.test"
    query = parse_qs(parsed.query)
    assert query["X-Amz-Algorithm"] == ["AWS4-HMAC-SHA256"]
    assert query["X-Amz-Expires"] == ["900"]
    signed = query["X-Amz-SignedHeaders"][0]
    assert "content-type" in signed and "x-amz-meta-file-id" in signed
    assert "acl" not in signed
    assert backend.internal.meta.endpoint_url == "http://internal.test:9000"


@pytest.mark.asyncio
async def test_download_presign_has_safe_disposition_and_version(sdk):
    backend, _ = sdk
    url = await backend.generate_presigned_get_url(
        "vmis-private",
        "file",
        'attachment; filename="test.pdf"',
        300,
        version_id="verified-version",
    )
    query = parse_qs(urlsplit(url).query)
    assert query["versionId"] == ["verified-version"]
    assert query["response-content-disposition"] == ['attachment; filename="test.pdf"']
    assert query["response-content-type"] == ["application/octet-stream"]


@pytest.mark.asyncio
async def test_avatar_presign_uses_image_mime_and_rejects_active_content(sdk):
    backend, _ = sdk
    url = await backend.generate_presigned_get_url(
        "vmis-private",
        "avatar",
        'inline; filename="photo.png"',
        300,
        response_content_type="image/png",
    )
    query = parse_qs(urlsplit(url).query)
    assert query["response-content-type"] == ["image/png"]
    assert query["response-content-disposition"] == ['inline; filename="photo.png"']
    with pytest.raises(ValueError, match="Unsupported download response type"):
        await backend.generate_presigned_get_url(
            "vmis-private", "avatar", "inline", 300, response_content_type="text/html"
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("mime", ["application/pdf", "image/jpeg", "image/png"])
async def test_document_preview_presign_keeps_mime_disposition_and_version(sdk, mime):
    backend, _ = sdk
    url = await backend.generate_presigned_get_url(
        "vmis-private",
        "verified-consent",
        'inline; filename="consent"',
        300,
        version_id="verified-version",
        response_content_type=mime,
    )
    parsed = urlsplit(url)
    query = parse_qs(parsed.query)
    assert parsed.scheme == "https" and parsed.netloc == "storage.test"
    assert query["response-content-type"] == [mime]
    assert query["response-content-disposition"] == ['inline; filename="consent"']
    assert query["versionId"] == ["verified-version"]
    assert query["X-Amz-Expires"] == ["300"]
    assert query["X-Amz-Algorithm"] == ["AWS4-HMAC-SHA256"]


@pytest.mark.asyncio
@pytest.mark.parametrize("mime", ["image/svg+xml", "image/webp"])
async def test_badge_presign_uses_verified_artwork_mime(sdk, mime):
    backend, _ = sdk
    url = await backend.generate_presigned_get_url(
        "vmis-private", "badge", "inline", 300, response_content_type=mime
    )
    query = parse_qs(urlsplit(url).query)
    assert query["response-content-type"] == [mime]
    assert query["response-content-disposition"] == ["inline"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mime",
    [
        "text/html",
        "application/javascript",
        "application/pdf\r\nInjected: value",
    ],
)
async def test_preview_presign_rejects_unsupported_types_before_signing(
    sdk, monkeypatch, mime
):
    backend, _ = sdk

    def unexpected_signing(**kwargs):
        pytest.fail("An unsupported response type must not reach the SDK signer")

    monkeypatch.setattr(backend.public, "generate_presigned_url", unexpected_signing)
    with pytest.raises(ValueError, match="Unsupported download response type"):
        await backend.generate_presigned_get_url(
            "vmis-private", "file", "inline", 300, response_content_type=mime
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("key", ["file-id", "File-Id", "FILE-ID", "fIlE-iD"])
async def test_head_normalizes_metadata_header_names_without_changing_values(sdk, key):
    backend, stub = sdk
    stub.add_response(
        "head_object",
        {
            "ContentLength": 8,
            "ContentType": "image/png",
            "ETag": '"abcd"',
            "Metadata": {key: "Exact-Identity", "Other-Key": "Exact-Value"},
        },
        {"Bucket": "vmis-private", "Key": "avatar"},
    )
    with stub:
        info = await backend.head_object("vmis-private", "avatar")
    assert info.metadata == {"file-id": "Exact-Identity", "other-key": "Exact-Value"}


@pytest.mark.asyncio
async def test_head_rejects_ambiguous_case_colliding_metadata(sdk):
    backend, stub = sdk
    stub.add_response(
        "head_object",
        {
            "ContentLength": 8,
            "ContentType": "image/png",
            "ETag": '"abcd"',
            "Metadata": {"file-id": "expected-id", "File-Id": "different-id"},
        },
        {"Bucket": "vmis-private", "Key": "avatar"},
    )
    with stub, pytest.raises(ObjectChanged, match="ambiguous object metadata"):
        await backend.head_object("vmis-private", "avatar")


@pytest.mark.asyncio
async def test_head_range_copy_and_delete_exact_s3_operations(sdk):
    backend, stub = sdk
    stub.add_response("head_bucket", {}, {"Bucket": "vmis-private"})
    stub.add_response(
        "head_object",
        {
            "ContentLength": 8,
            "ContentType": "application/pdf",
            "ETag": '"abcd"',
            "Metadata": {"file-id": "uuid"},
        },
        {"Bucket": "vmis-private", "Key": "stage"},
    )
    stream = StreamingBody(io.BytesIO(b"%PDF-1.7"), 8)
    stub.add_response(
        "get_object",
        {"Body": stream},
        {
            "Bucket": "vmis-private",
            "Key": "stage",
            "Range": "bytes=0-7",
            "IfMatch": '"abcd"',
        },
    )
    stub.add_response(
        "copy_object",
        {"CopyObjectResult": {"ETag": '"abcd"'}},
        {
            "Bucket": "vmis-private",
            "Key": "final",
            "CopySource": {"Bucket": "vmis-private", "Key": "stage"},
            "CopySourceIfMatch": '"abcd"',
            "MetadataDirective": "COPY",
        },
    )
    stub.add_response(
        "delete_object",
        {},
        {"Bucket": "vmis-private", "Key": "final", "VersionId": "version"},
    )
    with stub:
        await backend.health_check("vmis-private")
        info = await backend.head_object("vmis-private", "stage")
        assert info.size_bytes == 8
        assert (
            await backend.get_object_range("vmis-private", "stage", 8, etag=info.etag)
            == b"%PDF-1.7"
        )
        await backend.copy_object("vmis-private", "stage", "final", etag=info.etag)
        await backend.delete_object("vmis-private", "final", version_id="version")
        stub.assert_no_pending_responses()
    assert stream._raw_stream.closed


@pytest.mark.asyncio
async def test_checksum_stream_is_bounded_and_closed(sdk):
    backend, stub = sdk
    content = b"%PDF-1.7"
    stream = StreamingBody(io.BytesIO(content), len(content))
    stub.add_response(
        "get_object",
        {"Body": stream},
        {"Bucket": "vmis-private", "Key": "stage", "IfMatch": '"abcd"'},
    )
    with stub:
        actual = await backend.checksum_sha256(
            "vmis-private", "stage", etag='"abcd"', max_bytes=64
        )
    assert actual == hashlib.sha256(content).hexdigest() and stream._raw_stream.closed


@pytest.mark.asyncio
async def test_provider_errors_do_not_leak_credentials_or_raw_details(sdk, caplog):
    backend, stub = sdk
    stub.add_client_error(
        "head_object",
        "NoSuchKey",
        "application-test-secret",
        404,
        expected_params={"Bucket": "vmis-private", "Key": "stage"},
    )
    stub.add_client_error(
        "head_bucket",
        "AccessDenied",
        "application-test-secret",
        403,
        expected_params={"Bucket": "vmis-private"},
    )
    with stub:
        with pytest.raises(ObjectNotFound) as exc:
            await backend.head_object("vmis-private", "stage")
        assert "application-test-secret" not in str(exc.value)
        with pytest.raises(ObjectStorageUnavailable):
            await backend.health_check("vmis-private")
    assert "application-test-secret" not in caplog.text


@pytest.mark.asyncio
async def test_copy_race_is_a_provider_neutral_conflict(sdk):
    backend, stub = sdk
    stub.add_client_error(
        "copy_object",
        "PreconditionFailed",
        "changed",
        412,
        expected_params={
            "Bucket": "vmis-private",
            "Key": "final",
            "CopySource": {"Bucket": "vmis-private", "Key": "stage"},
            "CopySourceIfMatch": '"abcd"',
            "MetadataDirective": "COPY",
        },
    )
    with stub, pytest.raises(ObjectChanged):
        await backend.copy_object("vmis-private", "stage", "final", etag='"abcd"')


@pytest.mark.asyncio
async def test_sdk_io_does_not_run_on_event_loop(sdk):
    backend, _ = sdk
    main = threading.get_ident()

    def operation():
        assert threading.get_ident() != main
        return "ok"

    assert await backend._call("thread_test", operation) == "ok"


@pytest.mark.asyncio
async def test_multipart_exact_operations_and_listing(sdk):
    backend, stub = sdk
    common = {"Bucket": "vmis-private", "Key": "stage", "UploadId": "upload"}
    stub.add_response(
        "create_multipart_upload",
        {"UploadId": "upload"},
        {
            "Bucket": "vmis-private",
            "Key": "stage",
            "ContentType": "application/pdf",
            "Metadata": {"file-id": "uuid"},
        },
    )
    stub.add_response(
        "list_parts",
        {
            "IsTruncated": False,
            "Parts": [{"PartNumber": 1, "ETag": '"abcd"', "Size": 8}],
        },
        {**common, "PartNumberMarker": 0, "MaxParts": 1000},
    )
    stub.add_response(
        "complete_multipart_upload",
        {"ETag": '"abcd-1"'},
        {**common, "MultipartUpload": {"Parts": [{"PartNumber": 1, "ETag": '"abcd"'}]}},
    )
    stub.add_response("abort_multipart_upload", {}, common)
    with stub:
        assert (
            await backend.initiate_multipart_upload(
                "vmis-private", "stage", "application/pdf", {"file-id": "uuid"}
            )
            == "upload"
        )
        parts = await backend.list_multipart_parts("vmis-private", "stage", "upload")
        assert parts == [UploadedPart(1, '"abcd"', 8)]
        await backend.complete_multipart_upload(
            "vmis-private", "stage", "upload", parts
        )
        await backend.abort_multipart_upload("vmis-private", "stage", "upload")
        stub.assert_no_pending_responses()
