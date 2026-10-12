"""Avatar workflows with real migrated PostgreSQL and injected object storage."""

import hashlib
import uuid
from io import BytesIO
from unittest.mock import AsyncMock

import pytest
import test_onboarding_integration as flows
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import select

from app.modules.files.constants import FileStatus
from app.modules.files.models import File, FileUploadSession
from app.modules.files.services.avatar_images import validate_avatar_image
from app.modules.files.services.cleanup import FileCleanupService
from app.modules.onboarding.models import AuditLog
from app.modules.users.models import UserProfile

api = flows.api
files_api = flows.files_api
workflow = flows.workflow
pytestmark = flows.pytestmark


def image_bytes(format="PNG", size=(32, 24), *, animated=False):
    output = BytesIO()
    image = Image.new("RGB", size, "#cf4215")
    image.save(
        output,
        format,
        **(
            {"save_all": True, "append_images": [Image.new("RGB", size, "blue")]}
            if animated
            else {}
        ),
    )
    return output.getvalue()


async def upload(w, *, as_user="volunteer", body=None, mime="image/png", expected=200):
    content = image_bytes() if body is None else body
    result = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "avatar.png" if mime == "image/png" else "avatar.jpg",
            "content_type": mime,
            "size_bytes": len(content),
            "purpose": "USER_AVATAR",
            "checksum_sha256": hashlib.sha256(content).hexdigest(),
        },
        as_user=as_user,
        expected=201,
    )
    assert result["upload_type"] == "SINGLE"
    session = await w["db"].get(
        FileUploadSession, uuid.UUID(result["upload_session_id"])
    )
    w["storage"].put(
        w["files"].settings.s3_private_bucket,
        session.upload_object_key,
        content,
        mime,
        {"file-id": result["file_id"]},
    )
    await flows.call(
        w,
        "POST",
        f"/files/uploads/{session.id}/complete",
        as_user=as_user,
        expected=expected,
    )
    return uuid.UUID(result["file_id"])


async def attach(w, file_id, *, as_user="volunteer", expected=200):
    return await flows.call(
        w,
        "PATCH",
        "/me/avatar",
        {"file_id": str(file_id)},
        as_user=as_user,
        expected=expected,
    )


@pytest.mark.parametrize("mime,format", [("image/png", "PNG"), ("image/jpeg", "JPEG")])
async def test_upload_attach_identity_and_private_inline_display(
    workflow, monkeypatch, mime, format
):
    w = workflow
    assert await flows.call(w, "GET", "/me/avatar", as_user="volunteer") is None
    file_id = await upload(w, mime=mime, body=image_bytes(format))
    file = await w["db"].get(File, file_id)
    assert file.attributes == {"avatar_validated": True, "width": 32, "height": 24}
    assert file.is_temporary
    assert (await attach(w, file_id))["avatar_file_id"] == str(file_id)
    await w["db"].refresh(file)
    assert not file.is_temporary and file.expires_at is None
    identity = await flows.call(w, "GET", "/auth/me", as_user="volunteer")
    assert identity["avatar_file_id"] == str(file_id)
    assert "download_url" not in identity
    presign = AsyncMock(wraps=w["storage"].generate_presigned_get_url)
    monkeypatch.setattr(w["storage"], "generate_presigned_get_url", presign)
    result = await flows.call(w, "GET", "/me/avatar", as_user="volunteer")
    assert result["file_id"] == str(file_id) and result["expires_at"]
    assert presign.call_args.args[2].startswith("inline;")
    assert presign.call_args.kwargs["response_content_type"] == mime
    response = await w["client"].get(
        "/api/v1/me/avatar", headers=w["headers"]["volunteer"]
    )
    assert response.headers["cache-control"] == "no-store"
    assert await flows.call(w, "GET", "/me/avatar", as_user="other_volunteer") is None
    await flows.call(w, "GET", "/me/avatar", as_user="anonymous", expected=401)


async def test_replace_remove_idempotence_and_cleanup(workflow):
    w = workflow
    first, second = await upload(w), await upload(w)
    await attach(w, first)
    await attach(w, first)
    assert (
        len(
            list(
                (
                    await w["db"].scalars(
                        select(AuditLog).where(
                            AuditLog.action == "AVATAR_UPDATED",
                            AuditLog.entity_id == w["users"]["volunteer"],
                        )
                    )
                ).all()
            )
        )
        == 1
    )
    await attach(w, second)
    old = await w["db"].get(File, first, populate_existing=True)
    assert old.status == FileStatus.DELETED and old.is_temporary and old.expires_at
    cleanup = FileCleanupService(w["db"], w["files"].settings, w["storage"])
    assert (await cleanup.clean_file(first))[0]
    assert (await w["db"].get(File, second)).status == FileStatus.READY
    assert (await flows.call(w, "DELETE", "/me/avatar", as_user="volunteer"))[
        "avatar_file_id"
    ] is None
    await flows.call(w, "DELETE", "/me/avatar", as_user="volunteer")
    assert (await flows.call(w, "GET", "/auth/me", as_user="volunteer"))[
        "avatar_file_id"
    ] is None
    assert await flows.call(w, "GET", "/me/avatar", as_user="volunteer") is None
    assert (await cleanup.clean_file(second))[0]


async def test_other_owner_unknown_fields_and_wrong_purpose_are_rejected(workflow):
    w = workflow
    foreign = await upload(w, as_user="other_volunteer")
    await attach(w, foreign, expected=404)
    await attach(w, uuid.uuid4(), expected=404)
    file_id = await upload(w)
    await flows.call(
        w,
        "PATCH",
        "/me/avatar",
        {"file_id": str(file_id), "user_id": str(w["users"]["admin"])},
        as_user="volunteer",
        expected=422,
    )
    file = await w["db"].get(File, file_id)
    file.purpose = "GENERAL_PRIVATE_DOCUMENT"
    await w["db"].commit()
    await attach(w, file_id, expected=422)
    profile = await w["db"].get(UserProfile, w["users"]["volunteer"])
    assert profile.profile_image_file_id is None


async def test_pending_unverified_and_expired_files_cannot_be_attached(workflow):
    from datetime import timedelta

    from app.modules.onboarding.services.common import now

    w = workflow
    file_id = await upload(w)
    file = await w["db"].get(File, file_id)
    file.attributes = {}
    await w["db"].commit()
    await attach(w, file_id, expected=422)
    file = await w["db"].get(File, file_id, populate_existing=True)
    assert file.is_temporary
    file.attributes = {"avatar_validated": True}
    file.expires_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    await attach(w, file_id, expected=409)
    pending = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "pending.png",
            "content_type": "image/png",
            "size_bytes": 100,
            "purpose": "USER_AVATAR",
        },
        as_user="volunteer",
        expected=201,
    )
    await attach(w, pending["file_id"], expected=409)


@pytest.mark.parametrize(
    "content",
    [
        b"\x89PNG\r\n\x1a\ninvalid",
        image_bytes(size=(4097, 1)),
        image_bytes(animated=True),
    ],
)
async def test_malformed_oversized_dimensions_and_animated_bytes_rejected(
    workflow, content
):
    file_id = await upload(workflow, body=content, expected=422)
    file = await workflow["db"].get(File, file_id, populate_existing=True)
    assert file.status != FileStatus.READY
    assert not file.attributes or not file.attributes.get("avatar_validated")


async def test_upload_policy_enforces_size_type_and_single_upload(workflow):
    w = workflow
    for change in [
        {"size_bytes": 5 * 1024 * 1024 + 1},
        {"content_type": "image/svg+xml", "filename": "avatar.svg"},
        {"content_type": "image/gif", "filename": "avatar.gif"},
    ]:
        await flows.call(
            w,
            "POST",
            "/files/uploads",
            {
                "filename": "photo.png",
                "content_type": "image/png",
                "size_bytes": 100,
                "purpose": "USER_AVATAR",
                **change,
            },
            as_user="volunteer",
            expected=413 if "size_bytes" in change else 422,
        )
    await flows.call(
        w,
        "POST",
        "/files/multipart/initiate",
        {
            "filename": "photo.png",
            "content_type": "image/png",
            "size_bytes": 100,
            "purpose": "USER_AVATAR",
        },
        as_user="volunteer",
        expected=422,
    )


async def test_audit_failure_rolls_back_reference_promotion_and_retirement(
    workflow, monkeypatch
):
    w = workflow
    first, second = await upload(w), await upload(w)
    await attach(w, first)
    monkeypatch.setattr(
        "app.modules.users.services.avatars.emit",
        AsyncMock(side_effect=HTTPException(503, "Audit unavailable")),
    )
    await attach(w, second, expected=503)
    profile = await w["db"].get(
        UserProfile, w["users"]["volunteer"], populate_existing=True
    )
    assert profile.profile_image_file_id == first
    assert (
        await w["db"].get(File, first, populate_existing=True)
    ).status == FileStatus.READY
    assert (await w["db"].get(File, second, populate_existing=True)).is_temporary
    await flows.call(w, "DELETE", "/me/avatar", as_user="volunteer", expected=503)
    profile = await w["db"].get(
        UserProfile, w["users"]["volunteer"], populate_existing=True
    )
    assert profile.profile_image_file_id == first


async def test_missing_profile_is_created_and_update_permission_is_required(workflow):
    from app.modules.auth.services.security import create_access_token
    from app.modules.users.models import User, UserStatus

    w = workflow
    user = User(
        email="avatar-restricted@example.com",
        username="avatar-restricted",
        password_hash="unused",
        status=UserStatus.ACTIVE,
    )
    w["db"].add(user)
    await w["db"].commit()
    w["headers"]["restricted"] = {
        "Authorization": "Bearer " + create_access_token(user.id, w["settings"])
    }
    await flows.call(w, "DELETE", "/me/avatar", as_user="restricted", expected=403)
    file_id = await upload(w)
    await attach(w, file_id, as_user="restricted", expected=403)
    profile = await w["db"].get(UserProfile, w["users"]["volunteer"])
    await w["db"].delete(profile)
    await w["db"].commit()
    await attach(w, file_id)
    assert (
        await w["db"].get(UserProfile, w["users"]["volunteer"])
    ).profile_image_file_id == file_id


async def test_decoder_rejects_mime_mismatch_and_truncated_jpeg():
    for content, mime in [
        (image_bytes(), "image/jpeg"),
        (image_bytes("JPEG")[:-8], "image/jpeg"),
    ]:
        with pytest.raises(HTTPException) as error:
            validate_avatar_image(content, mime)
        assert error.value.status_code == 422
