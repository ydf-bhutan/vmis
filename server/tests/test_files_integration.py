"""Real PostgreSQL and API, with an injected storage Protocol fake. Each test rolls back."""

import hashlib
import uuid
from datetime import timedelta

import pytest
import pytest_asyncio
import test_locations_integration as geography_tests
from fake_object_storage import FakeObjectStorage
from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import get_settings
from app.main import app
from app.modules.files.constants import (
    GENERAL_PRIVATE_DOCUMENT,
    FileStatus,
    ScanStatus,
    UploadStatus,
)
from app.modules.files.models import File, FileUploadSession
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services.cleanup import FileCleanupService
from app.modules.files.services.files import FileService
from app.modules.files.services.validation import utcnow
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.seeders.file_permissions import FILE_PERMISSIONS, OWN_FILE_PERMISSIONS

PDF = b"%PDF-1.7\n1 0 obj <</Type /Catalog>> endobj\n%%EOF\n"
PREFIX = "/api/v1/files"
api = geography_tests.api
pytestmark = geography_tests.pytestmark


@pytest_asyncio.fixture
async def files_api(api):
    db = api[1]
    permissions = {}
    for code, (name, description) in FILE_PERMISSIONS.items():
        row = await db.scalar(select(Permission).where(Permission.code == code))
        if row is None:
            row = Permission(
                code=code, name=name, description=description, module="files"
            )
            db.add(row)
            await db.flush()
        permissions[code] = row
    admin_role = await db.scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    own_role = Role(code="TEST_FILE_UPLOADER", name="Test file uploader")
    db.add(own_role)
    await db.flush()
    from app.modules.users.models import User

    ordinary = await db.scalar(
        select(User).where(User.email == "location-user@example.com")
    )
    admin = await db.scalar(
        select(User).where(User.email == "location-admin@example.com")
    )
    db.add(UserRole(user_id=ordinary.id, role_id=own_role.id))
    for code, row in permissions.items():
        db.add(RolePermission(role_id=admin_role.id, permission_id=row.id))
        if code in OWN_FILE_PERMISSIONS:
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


async def test_single_upload_verify_download_and_soft_delete(files_api, caplog):
    ctx = files_api
    result, upload = await initiate(
        ctx, checksum_sha256=hashlib.sha256(PDF).hexdigest()
    )
    assert result["required_headers"]["x-amz-meta-file-id"] == result["file_id"]
    assert "staging" in result["upload_url"]
    put(ctx, result, upload)
    r = await complete(ctx, result)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["status"] == "READY" and data["scan_status"] == "NOT_CONFIGURED"
    assert (
        data["detected_mime_type"] == "application/pdf"
        and data["checksum_sha256"] == hashlib.sha256(PDF).hexdigest()
    )
    assert not {"bucket", "object_key", "version_id", "etag"} & data.keys()
    r = await ctx[0].post(
        PREFIX + "/" + result["file_id"] + "/download-url", headers=ctx[5]
    )
    assert r.status_code == 200, r.text
    assert (
        "/files/" in r.json()["data"]["download_url"]
        and "staging/" not in r.json()["data"]["download_url"]
    )
    assert r.headers["cache-control"] == "no-store"
    # Replay of still-valid upload URL changes staging only, never verified bytes.
    put(ctx, result, upload, b"<script>bad</script>")
    file = await ctx[1].get(File, uuid.UUID(result["file_id"]))
    assert ctx[2].objects[(file.bucket, file.object_key)].body == PDF
    r = await complete(ctx, result)
    assert r.status_code == 200 and ctx[2].copy_count == 1
    assert "test-secret-signature" not in caplog.text
    r = await ctx[0].delete(PREFIX + "/" + result["file_id"], headers=ctx[5])
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "DELETED"
    r = await ctx[0].get(PREFIX + "/" + result["file_id"], headers=ctx[5])
    assert r.status_code == 404
    assert (file.bucket, file.object_key) in ctx[
        2
    ].objects  # logical deletion preserves bytes


@pytest.mark.parametrize(
    "change,expected",
    [
        ("missing", 409),
        ("size", 422),
        ("mime", 422),
        ("signature", 422),
        ("identity", 422),
        ("checksum", 422),
    ],
)
async def test_finalize_validates_authoritative_object(files_api, change, expected):
    ctx = files_api
    result, upload = await initiate(
        ctx,
        checksum_sha256=hashlib.sha256(PDF).hexdigest()
        if change == "checksum"
        else None,
    )
    if change != "missing":
        body = (
            PDF[:-1]
            if change == "size"
            else (b"x" * len(PDF) if change in {"signature", "checksum"} else PDF)
        )
        if change == "checksum":
            body = PDF.replace(b"Catalog", b"CATALOG")
        put(
            ctx,
            result,
            upload,
            body,
            mime="image/png" if change == "mime" else "application/pdf",
            metadata={} if change == "identity" else None,
        )
    r = await complete(ctx, result)
    assert r.status_code == expected, r.text
    file = await ctx[1].get(File, uuid.UUID(result["file_id"]))
    assert file.status == (
        FileStatus.PENDING_UPLOAD if change == "missing" else FileStatus.REJECTED
    )


async def test_permission_and_owner_boundaries(files_api):
    ctx = files_api
    r = await ctx[0].post(
        PREFIX + "/uploads",
        json={
            "filename": "test.pdf",
            "content_type": "application/pdf",
            "size_bytes": len(PDF),
            "purpose": GENERAL_PRIVATE_DOCUMENT,
        },
    )
    assert r.status_code == 401
    result, upload = await initiate(ctx, headers=ctx[4])
    put(ctx, result, upload)
    r = await complete(ctx, result, headers=ctx[5])
    assert r.status_code == 404
    for method, path in [("GET", ""), ("POST", "/download-url"), ("DELETE", "")]:
        r = await ctx[0].request(
            method, PREFIX + "/" + result["file_id"] + path, headers=ctx[5]
        )
        assert r.status_code == 404
    r = await ctx[0].get(PREFIX + "/" + result["file_id"], headers=ctx[4])
    assert r.status_code == 200
    r = await ctx[0].get(PREFIX + "/storage/health", headers=ctx[5])
    assert r.status_code == 403


async def test_expired_session_and_storage_unavailable(files_api):
    ctx = files_api
    result, upload = await initiate(ctx)
    upload.created_at = utcnow() - timedelta(hours=3)
    upload.expires_at = utcnow() - timedelta(hours=2)
    await ctx[1].commit()
    r = await complete(ctx, result)
    assert r.status_code == 409
    assert upload.status == UploadStatus.EXPIRED
    ctx[2].available = False
    r = await ctx[0].post(
        PREFIX + "/uploads",
        json={
            "filename": "test.pdf",
            "content_type": "application/pdf",
            "size_bytes": len(PDF),
            "purpose": GENERAL_PRIVATE_DOCUMENT,
        },
        headers=ctx[5],
    )
    assert r.status_code == 503
    r = await ctx[0].get(PREFIX + "/" + result["file_id"], headers=ctx[5])
    assert r.status_code == 200


async def test_promote_with_domain_transaction_and_ownership(files_api):
    ctx = files_api
    result, upload = await initiate(ctx)
    put(ctx, result, upload)
    assert (await complete(ctx, result)).status_code == 200
    owner = FileActor(ctx[7], frozenset(OWN_FILE_PERMISSIONS))
    with pytest.raises(HTTPException):
        await ctx[3].require_attachable_file(
            owner, uuid.UUID(result["file_id"]), allowed_purposes={"OTHER"}
        )
    file = await ctx[3].promote_file(
        owner, uuid.UUID(result["file_id"]), allowed_purposes={GENERAL_PRIVATE_DOCUMENT}
    )
    await ctx[1].commit()
    assert not file.is_temporary and file.expires_at is None
    r = await ctx[0].delete(PREFIX + "/" + result["file_id"], headers=ctx[5])
    assert r.status_code == 409

    async def deny(_file):
        return False

    with pytest.raises(HTTPException):
        await ctx[3].create_domain_download_url(
            uuid.UUID(result["file_id"]), actor=owner, authorize=deny
        )
    response = await ctx[0].delete(PREFIX + "/" + result["file_id"], headers=ctx[4])
    assert (
        response.status_code == 409
    )  # even an administrator needs future domain retention authority


async def test_cleanup_idempotent_preserves_ready_until_temporary_expiry(files_api):
    ctx = files_api
    result, upload = await initiate(ctx)
    put(ctx, result, upload)
    assert (await complete(ctx, result)).status_code == 200
    cleaner = FileCleanupService(ctx[1], ctx[3].settings, ctx[2])
    summary = await cleaner.run()
    assert summary.purged == 0 and summary.staging_cleaned == 0
    upload.last_presigned_expires_at = utcnow() - timedelta(minutes=10)
    await ctx[1].commit()
    summary = await cleaner.run()
    assert summary.staging_cleaned == 1 and summary.purged == 0
    file = await ctx[1].get(File, uuid.UUID(result["file_id"]))
    assert file.status == FileStatus.READY
    file.expires_at = utcnow() - timedelta(hours=1)
    await ctx[1].commit()
    summary = await cleaner.run()
    assert summary.purged == 1
    summary = await cleaner.run()
    assert summary.purged == 0
    assert file.purged_at and file.deleted_at


async def test_cleanup_storage_failure_is_retryable(files_api):
    ctx = files_api
    result, upload = await initiate(ctx)
    put(ctx, result, upload)
    assert (await complete(ctx, result)).status_code == 200
    r = await ctx[0].delete(PREFIX + "/" + result["file_id"], headers=ctx[5])
    assert r.status_code == 200
    ctx[2].fail_delete = True
    cleaner = FileCleanupService(ctx[1], ctx[3].settings, ctx[2])
    summary = await cleaner.run()
    assert summary.failed == 1
    ctx[2].fail_delete = False
    summary = await cleaner.run()
    assert summary.purged == 1


async def test_multipart_flow_part_sizes_complete_idempotent_and_abort(files_api):
    ctx = files_api
    body = PDF + b"\0" * (12 * 1024**2 - len(PDF))
    result, upload = await initiate(ctx, body=body, force_multipart=True)
    assert result["total_parts"] == 2 and result["upload_url"] is None
    parts = []
    for number in range(1, 3):
        r = await ctx[0].post(
            PREFIX
            + "/multipart/"
            + result["upload_session_id"]
            + f"/parts/{number}/presign",
            headers=ctx[5],
        )
        assert r.status_code == 200, r.text
        part = body[
            (number - 1) * result["part_size_bytes"] : number
            * result["part_size_bytes"]
        ]
        assert r.json()["data"]["size_bytes"] == len(part)
        ctx[2].parts[upload.multipart_upload_id][number] = part
    stored = await ctx[2].list_multipart_parts(
        "vmis-private", upload.upload_object_key, upload.multipart_upload_id
    )
    parts = [{"part_number": p.part_number, "etag": p.etag} for p in stored]
    r = await ctx[0].post(
        PREFIX + "/multipart/" + result["upload_session_id"] + "/parts/3/presign",
        headers=ctx[5],
    )
    assert r.status_code == 422
    url = PREFIX + "/multipart/" + result["upload_session_id"] + "/complete"
    for _ in range(2):
        r = await ctx[0].post(url, json={"parts": parts}, headers=ctx[5])
        assert r.status_code == 200, r.text
    assert ctx[2].copy_count == 1
    r = await ctx[0].post(
        PREFIX + "/multipart/" + result["upload_session_id"] + "/abort", headers=ctx[5]
    )
    assert r.status_code == 409
    abandoned, session = await initiate(ctx, body=body, force_multipart=True)
    for _ in range(2):
        r = await ctx[0].post(
            PREFIX + "/multipart/" + abandoned["upload_session_id"] + "/abort",
            headers=ctx[5],
        )
        assert r.status_code == 200, r.text
    assert session.multipart_upload_id not in ctx[2].multipart
    r = await ctx[0].post(
        PREFIX + "/multipart/" + abandoned["upload_session_id"] + "/parts/1/presign",
        headers=ctx[5],
    )
    assert r.status_code == 409


async def test_reconcile_publication_before_database_commit(files_api):
    ctx = files_api
    result, upload = await initiate(ctx)
    put(ctx, result, upload)
    file = await ctx[1].get(File, uuid.UUID(result["file_id"]))
    staged = await ctx[2].head_object(file.bucket, upload.upload_object_key)
    await ctx[2].copy_object(
        file.bucket, upload.upload_object_key, file.object_key, etag=staged.etag
    )
    # Model a previous successful copy followed by a failed DB commit.
    r = await complete(ctx, result)
    assert r.status_code == 200, r.text
    assert ctx[2].copy_count == 1


async def test_missing_ready_object_is_not_given_download_url(files_api):
    ctx = files_api
    result, upload = await initiate(ctx)
    put(ctx, result, upload)
    assert (await complete(ctx, result)).status_code == 200
    file = await ctx[1].get(File, uuid.UUID(result["file_id"]))
    del ctx[2].objects[(file.bucket, file.object_key)]
    r = await ctx[0].post(
        PREFIX + "/" + result["file_id"] + "/download-url", headers=ctx[5]
    )
    assert r.status_code == 409


async def test_scanner_infected_object_never_becomes_ready(files_api):
    ctx = files_api

    class InfectedScanner:
        async def scan(self, file, storage, object_key):
            return ScanStatus.INFECTED

    ctx[3].scanner = InfectedScanner()
    result, upload = await initiate(ctx)
    put(ctx, result, upload)
    response = await complete(ctx, result)
    assert response.status_code == 422
    file = await ctx[1].get(File, uuid.UUID(result["file_id"]))
    assert file.status == FileStatus.REJECTED
    assert file.scan_status == ScanStatus.INFECTED


async def test_lost_multipart_identifier_is_recovered_by_exact_key(files_api):
    ctx = files_api
    result, upload = await initiate(ctx, force_multipart=True)
    provider_id = upload.multipart_upload_id
    upload.multipart_upload_id = None
    upload.status = UploadStatus.FAILED
    upload.created_at = utcnow() - timedelta(hours=3)
    upload.expires_at = utcnow() - timedelta(hours=2)
    file = await ctx[1].get(File, uuid.UUID(result["file_id"]))
    file.expires_at = utcnow() - timedelta(hours=1)
    await ctx[1].commit()
    # A different legitimate multipart upload must never be swept by this recovery.
    other_id = await ctx[2].initiate_multipart_upload(
        "vmis-private", "other/key", "application/pdf", {}
    )
    summary = await FileCleanupService(ctx[1], ctx[3].settings, ctx[2]).run()
    assert summary.purged == 1 and summary.staging_cleaned == 1
    assert provider_id not in ctx[2].multipart
    assert other_id in ctx[2].multipart


async def test_extra_object_metadata_is_rejected(files_api):
    ctx = files_api
    result, upload = await initiate(ctx)
    put(
        ctx,
        result,
        upload,
        metadata={"file-id": result["file_id"], "email": "private@example.com"},
    )
    assert (await complete(ctx, result)).status_code == 422


async def test_multipart_wrong_part_size_is_rejected_before_assembly(files_api):
    ctx = files_api
    body = PDF + b"\0" * (12 * 1024**2 - len(PDF))
    result, upload = await initiate(ctx, body=body, force_multipart=True)
    provider_id = upload.multipart_upload_id
    ctx[2].parts[upload.multipart_upload_id][1] = body[:1024]
    ctx[2].parts[upload.multipart_upload_id][2] = body[1024:]
    stored = await ctx[2].list_multipart_parts(
        "vmis-private", upload.upload_object_key, upload.multipart_upload_id
    )
    response = await ctx[0].post(
        PREFIX + "/multipart/" + result["upload_session_id"] + "/complete",
        json={
            "parts": [{"part_number": p.part_number, "etag": p.etag} for p in stored]
        },
        headers=ctx[5],
    )
    assert response.status_code == 409
    assert provider_id in ctx[2].multipart


async def test_seed_file_permissions_idempotent_and_role_scope(files_api, monkeypatch):
    from app.seeders.seed_rbac import seed

    ctx = files_api
    for name, value in {
        "ADMIN_EMAIL": "file-rbac@example.com",
        "ADMIN_USERNAME": "file-rbac",
        "ADMIN_PASSWORD": "file-rbac-validation-password",
        "ADMIN_FIRST_NAME": "File",
        "ADMIN_LAST_NAME": "Validation",
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    try:
        await seed(ctx[1])
        first = list((await ctx[1].scalars(select(RolePermission))).all())
        await seed(ctx[1])
        second = list((await ctx[1].scalars(select(RolePermission))).all())
        assert len(first) == len(second)
        for role, expected in [
            ("ADMIN", set(FILE_PERMISSIONS)),
            ("VOLUNTEER", OWN_FILE_PERMISSIONS),
            ("COORDINATOR", OWN_FILE_PERMISSIONS),
        ]:
            codes = set(
                (
                    await ctx[1].scalars(
                        select(Permission.code)
                        .join(
                            RolePermission,
                            RolePermission.permission_id == Permission.id,
                        )
                        .join(Role, Role.id == RolePermission.role_id)
                        .where(Role.code == role, Permission.module == "files")
                    )
                ).all()
            )
            assert codes == expected
    finally:
        get_settings.cache_clear()


async def test_file_identity_collision_regenerates_before_presigning(
    files_api, monkeypatch
):
    import app.modules.files.services.uploads as allocation

    ctx = files_api
    first, _upload = await initiate(ctx)
    candidates = iter(
        [uuid.UUID(first["file_id"]), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()]
    )
    with monkeypatch.context() as scoped:
        scoped.setattr(allocation.uuid, "uuid4", lambda: next(candidates))
        second, _upload = await initiate(ctx)
    assert second["file_id"] != first["file_id"]


async def test_corrupt_published_bytes_cannot_be_ready(files_api, monkeypatch):
    ctx = files_api
    result, upload = await initiate(
        ctx, checksum_sha256=hashlib.sha256(PDF).hexdigest()
    )
    put(ctx, result, upload)
    original = ctx[2].copy_object

    async def corrupt_copy(bucket, source, destination, *, etag):
        await original(bucket, source, destination, etag=etag)
        value = ctx[2].objects[(bucket, destination)]
        value.body = value.body.replace(b"Catalog", b"CATALOG")

    monkeypatch.setattr(ctx[2], "copy_object", corrupt_copy)
    response = await complete(ctx, result)
    assert response.status_code == 422
    file = await ctx[1].get(File, uuid.UUID(result["file_id"]))
    assert file.status == FileStatus.REJECTED and file.checksum_sha256 is None
