import io
import uuid
import zipfile
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.files.constants import GENERAL_PRIVATE_DOCUMENT, GENERAL_PRIVATE_IMAGE
from app.modules.files.policies.uploads import UploadPolicyRegistry
from app.modules.files.schemas.file import MultipartComplete, UploadCreate
from app.modules.files.services.validation import (
    content_disposition,
    detect_mime,
    detect_resource_document_mime,
    object_keys,
    safe_filename,
    validate_request,
)
from tests.support.storage import config


@pytest.mark.parametrize(
    "name,expected",
    [
        ("../../secret.pdf", "secret.pdf"),
        (r"C:\fakepath\photo.png", "photo.png"),
        ("<script>.pdf", "_script_.pdf"),
        (" consent.pdf ", "consent.pdf"),
    ],
)
def test_filename_sanitization(name, expected):
    assert safe_filename(name) == expected


@pytest.mark.parametrize(
    "name", ["\x00file.pdf", "file\r\n.pdf", ".", "\u202eimage.png"]
)
def test_control_and_empty_filenames_rejected(name):
    with pytest.raises(HTTPException):
        safe_filename(name)


def test_keys_use_only_server_ids_and_registered_purpose():
    file_id, session_id = uuid.uuid4(), uuid.uuid4()
    final, staging = object_keys(
        "production",
        GENERAL_PRIVATE_DOCUMENT,
        file_id,
        session_id,
        datetime(2026, 10, 5, tzinfo=UTC),
    )
    assert final == f"production/files/general-private-document/2026/10/{file_id}"
    assert staging == f"production/staging/{session_id}/{file_id}"
    assert final != staging


def test_download_disposition_has_no_header_injection():
    disposition = content_disposition('à½–à½¼à½‘à¼‹ "document.pdf')
    assert "\r" not in disposition and "\n" not in disposition
    assert "filename*=UTF-8''" in disposition
    assert '"document' not in disposition


@pytest.mark.parametrize(
    "body,mime",
    [
        (b"%PDF-1.7\n", "application/pdf"),
        (b"\x89PNG\r\n\x1a\n" + b"0" * 20, "image/png"),
        (b"\xff\xd8\xff\xe0" + b"0" * 20, "image/jpeg"),
    ],
)
def test_actual_signatures(body, mime):
    assert detect_mime(body) == mime


def test_html_disguised_as_image_rejected():
    with pytest.raises(HTTPException):
        detect_mime(b"<html><script>alert(1)</script></html>")


@pytest.mark.parametrize(
    "part,mime,main_type",
    [
        (
            "word/document.xml",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
        ),
        (
            "xl/workbook.xml",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
        ),
        (
            "ppt/presentation.xml",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml",
        ),
    ],
)
def test_supported_office_package_signatures(part, mime, main_type):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            f'<Types><Override PartName="/{part}" ContentType="{main_type}" /></Types>',
        )
        archive.writestr(part, "<document />")
    assert detect_resource_document_mime(buffer.getvalue(), mime) == mime


def test_invalid_office_package_rejected():
    with pytest.raises(HTTPException, match="document package is invalid"):
        detect_resource_document_mime(
            b"not a zip",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )


@pytest.mark.parametrize(
    "content_type,name,size,code",
    [
        ("image/svg+xml", "photo.svg", 10, 422),
        ("application/pdf", "report.exe", 10, 422),
        ("image/png", "image.png", 11 * 1024**2, 413),
    ],
)
def test_policy_rejects_unsafe_or_oversized(content_type, name, size, code):
    settings = config()
    policy = UploadPolicyRegistry(settings).get(
        GENERAL_PRIVATE_IMAGE
        if content_type.startswith("image/")
        else GENERAL_PRIVATE_DOCUMENT
    )
    with pytest.raises(HTTPException) as exc:
        validate_request(
            UploadCreate(
                filename=name,
                content_type=content_type,
                size_bytes=size,
                purpose=policy.purpose,
            ),
            policy,
            settings,
        )
    assert exc.value.status_code == code


def test_arbitrary_policy_and_client_storage_fields_rejected():
    settings = config()
    with pytest.raises(HTTPException):
        UploadPolicyRegistry(settings).get("UNKNOWN_PURPOSE")
    with pytest.raises(ValidationError):
        UploadCreate(
            filename="file.pdf",
            content_type="application/pdf",
            size_bytes=10,
            purpose=GENERAL_PRIVATE_DOCUMENT,
            bucket="other",
            visibility="PUBLIC",
        )


@pytest.mark.parametrize(
    "parts",
    [
        [{"part_number": 1, "etag": "a"}, {"part_number": 1, "etag": "b"}],
        [{"part_number": 2, "etag": "b"}, {"part_number": 1, "etag": "a"}],
        [{"part_number": 0, "etag": "a"}],
    ],
)
def test_duplicate_unordered_invalid_parts_rejected(parts):
    with pytest.raises(ValidationError):
        MultipartComplete(parts=parts)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"s3_public_endpoint_url": "http://user:secret@host"},
        {"s3_public_endpoint_url": "https://host/api"},
        {"multipart_part_size_bytes": 1024},
        {"multipart_max_parts": 10001},
        {"s3_presigned_download_ttl_seconds": 0},
        {"storage_enabled": True},
        {"app_env": "production", "storage_auto_create_buckets": True},
    ],
)
def test_invalid_storage_configuration_rejected(kwargs):
    with pytest.raises(ValidationError) as exc:
        config(**kwargs)
    assert "user:secret" not in str(exc.value)


def test_production_requires_https_and_secrets_are_redacted():
    values = {
        "storage_enabled": True,
        "s3_internal_endpoint_url": "http://rustfs:9000",
        "s3_public_endpoint_url": "http://storage.example.com",
        "s3_private_bucket": "vmis-private",
        "s3_access_key_id": "application-test-key",
        "s3_secret_access_key": "application-test-secret",
    }
    with pytest.raises(ValidationError):
        config(app_env="production", **values)
    settings = config(**values)
    assert "application-test-key" not in repr(settings)
    assert "application-test-secret" not in repr(settings)


def test_json_file_events_exclude_extra_sensitive_fields():
    import json
    import logging

    from app.modules.files.services.logging import FileEventFormatter

    record = logging.LogRecord("vmis.files", logging.INFO, "", 1, "ignored", (), None)
    record.operation = "download_authorized"
    record.file_id = "public-uuid"
    record.upload_url = "https://storage.test?secret-signature"
    record.secret_access_key = "sensitive-secret"
    event = json.loads(FileEventFormatter().format(record))
    assert event["operation"] == "download_authorized"
    assert "secret" not in json.dumps(event)
