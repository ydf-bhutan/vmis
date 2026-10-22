import uuid
from decimal import Decimal
from io import BytesIO
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from PIL import Image
from sqlalchemy import select, text

from app.modules.badge_rules.models import RecognitionLevel, RecognitionRule
from app.modules.files.constants import FileStatus
from app.modules.files.models import File, FileUploadSession
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.seeders.badge_permissions import BADGE_PERMISSIONS
from tests.support import onboarding as flows
from tests.support.badges import payload

api, files_api, workflow = flows.api, flows.files_api, flows.workflow

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def badges(workflow):
    w = workflow
    role = await w["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    for code in BADGE_PERMISSIONS:
        permission = await w["db"].scalar(
            select(Permission).where(Permission.code == code)
        )
        assert permission is not None
        w["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await w["db"].commit()
    return w


async def create(w, **values):
    return await flows.call(w, "POST", "/badge-rules", payload(**values), expected=201)


async def upload(
    w,
    body=None,
    mime="image/png",
    as_user="admin",
    expected=200,
    purpose="BADGE_ARTWORK",
):
    if body is None:
        out = BytesIO()
        Image.new("RGB", (32, 24), "orange").save(out, format="PNG")
        body = out.getvalue()
    suffix = "svg" if mime == "image/svg+xml" else "png"
    result = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": f"badge.{suffix}",
            "content_type": mime,
            "size_bytes": len(body),
            "purpose": purpose,
        },
        as_user=as_user,
        expected=201,
    )
    session = await w["db"].get(
        FileUploadSession, uuid.UUID(result["upload_session_id"])
    )
    w["storage"].put(
        w["files"].settings.s3_private_bucket,
        session.upload_object_key,
        body,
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


async def test_rule_crud_status_duplicates_and_manual_threshold(badges):
    w = badges
    row = await create(w, name=" QA Bronze ", description=" first badge ")
    assert row["name"] == "QA Bronze" and row["description"] == "first badge"
    assert Decimal(row["threshold_value"]) == 100
    assert row["code"].startswith("BADGE_")
    assert row["is_active"] is True
    initial_level = await w["db"].get(
        RecognitionLevel, uuid.UUID(row["recognition_level_id"])
    )
    assert initial_level.is_active is True
    path = "/badge-rules/" + row["id"]
    await flows.call(w, "POST", "/badge-rules", payload(name="qa BRONZE"), expected=409)
    assert (await flows.call(w, "GET", path))["recognition_level_id"] == row[
        "recognition_level_id"
    ]
    changed = await flows.call(
        w,
        "PUT",
        path,
        payload(
            name="QA Outstanding",
            measurement_type="VERIFIED_ACHIEVEMENT",
            award_method="MANUAL",
            threshold_value=None,
        ),
    )
    assert changed["threshold_value"] is None
    assert changed["code"] == row["code"]
    await flows.call(w, "PATCH", path + "/status", {"is_active": False})
    level = await w["db"].get(RecognitionLevel, uuid.UUID(row["recognition_level_id"]))
    await w["db"].refresh(level)
    assert not level.is_active
    await flows.call(w, "PATCH", path + "/status", {"is_active": True})
    await flows.call(w, "DELETE", path)
    assert await w["db"].get(RecognitionLevel, level.id) is None
    await flows.call(w, "GET", path, expected=404)


async def test_search_filters_pagination_options(badges):
    w = badges
    await create(w, name="QA Alpha", description="Needle")
    await create(
        w,
        name="QA %_ manual",
        measurement_type="VERIFIED_ACHIEVEMENT",
        threshold_value=None,
        award_method="MANUAL",
        is_active=False,
    )
    await create(
        w,
        name="QA Coordinator",
        eligible_user_type="COORDINATOR",
        measurement_type="COORDINATOR_SERVICE_YEARS",
        threshold_value="1",
    )
    response = await w["client"].get(
        "/api/v1/badge-rules?search=QA&page_size=2", headers=w["headers"]["admin"]
    )
    assert response.status_code == 200 and response.json()["meta"]["total_items"] == 3
    assert response.headers["cache-control"] == "no-store"
    assert len(await flows.call(w, "GET", "/badge-rules?search=needle")) == 1
    assert len(await flows.call(w, "GET", "/badge-rules?search=%25_")) == 1
    assert (
        len(
            await flows.call(
                w, "GET", "/badge-rules?is_active=false&award_method=MANUAL"
            )
        )
        == 1
    )
    assert (
        len(
            await flows.call(
                w,
                "GET",
                "/badge-rules?eligible_user_type=COORDINATOR&measurement_type=COORDINATOR_SERVICE_YEARS",
            )
        )
        == 1
    )
    options = await flows.call(w, "GET", "/badge-rules/options")
    assert options["artwork"]["purpose"] == "BADGE_ARTWORK"
    assert options["artwork"]["max_size_bytes"] <= 10 * 1024**2


async def test_all_routes_enforce_auth_and_permissions(badges):
    w, path = badges, "/badge-rules/" + str(uuid.uuid4())
    for method, target, body in [
        ("GET", "/badge-rules", None),
        ("GET", "/badge-rules/options", None),
        ("POST", "/badge-rules", payload()),
        ("GET", path, None),
        ("PUT", path, payload()),
        ("PATCH", path + "/status", {"is_active": False}),
        ("GET", path + "/artwork-url", None),
        ("DELETE", path, None),
    ]:
        await flows.call(w, method, target, body, as_user="anonymous", expected=401)
        await flows.call(w, method, target, body, as_user="volunteer", expected=403)


async def test_update_cannot_bypass_status_permission(badges):
    w = badges
    row = await create(w)
    role = await w["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    permission = await w["db"].scalar(
        select(Permission).where(Permission.code == "badge_rules.deactivate")
    )
    grant = await w["db"].get(RolePermission, (role.id, permission.id))
    await w["db"].delete(grant)
    await w["db"].commit()
    path = "/badge-rules/" + row["id"]
    await flows.call(w, "PUT", path, payload(name="Editing allowed"))
    await flows.call(w, "PUT", path, payload(is_active=False), expected=403)
    assert (await flows.call(w, "GET", path))["is_active"]


@pytest.mark.parametrize(
    "mime,content",
    [
        ("image/png", None),
        (
            "image/svg+xml",
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle cx="16" cy="16" r="10" fill="#cf4215"/></svg>',
        ),
    ],
)
async def test_private_artwork_promotion_replacement_removal_and_retirement(
    badges, monkeypatch, mime, content
):
    w = badges
    first = await upload(w, content, mime)
    row = await create(w, badge_file_id=str(first))
    file = await w["db"].get(File, first)
    await w["db"].refresh(file)
    assert not file.is_temporary and file.attributes["badge_artwork_validated"]
    path = "/badge-rules/" + row["id"]
    presign = AsyncMock(wraps=w["storage"].generate_presigned_get_url)
    monkeypatch.setattr(w["storage"], "generate_presigned_get_url", presign)
    access = await flows.call(w, "GET", path + "/artwork-url")
    assert access["file_id"] == str(first)
    assert presign.call_args.args[2].startswith("inline;")
    assert presign.call_args.kwargs["response_content_type"] == mime
    await flows.call(w, "DELETE", f"/files/{first}", expected=409)
    next_file = await upload(w)
    await flows.call(w, "PUT", path, payload(badge_file_id=str(next_file)))
    await w["db"].refresh(file)
    assert file.is_temporary and file.status == FileStatus.DELETED
    await flows.call(w, "PUT", path, payload(badge_file_id=None))
    assert await flows.call(w, "GET", path + "/artwork-url") is None
    retired = await w["db"].get(File, next_file)
    await w["db"].refresh(retired)
    assert retired.is_temporary and retired.deleted_at


async def test_foreign_or_wrong_purpose_artwork_and_duplicate_conflict_are_atomic(
    badges,
):
    w = badges
    other = await upload(w, as_user="volunteer")
    await flows.call(
        w, "POST", "/badge-rules", payload(badge_file_id=str(other)), expected=404
    )
    avatar = await upload(w, purpose="USER_AVATAR")
    await flows.call(
        w, "POST", "/badge-rules", payload(badge_file_id=str(avatar)), expected=422
    )
    first = await upload(w)
    row = await create(w, badge_file_id=str(first))
    await create(w, name="Other badge")
    replacement = await upload(w)
    await flows.call(
        w,
        "PUT",
        "/badge-rules/" + row["id"],
        payload(name="other BADGE", badge_file_id=str(replacement)),
        expected=409,
    )
    saved = await flows.call(w, "GET", "/badge-rules/" + row["id"])
    assert saved["name"] == row["name"] and saved["badge_file_id"] == str(first)
    for file_id, temporary in [(first, False), (replacement, True)]:
        file = await w["db"].get(File, file_id)
        await w["db"].refresh(file)
        assert file.is_temporary == temporary


async def test_referenced_rule_deletion_rolls_back_level_and_artwork(badges):
    w = badges
    artwork = await upload(w)
    row = await create(w, badge_file_id=str(artwork))
    await w["db"].execute(
        text(
            "CREATE TABLE qa_badge_reference (level_id uuid REFERENCES recognition_levels(id) ON DELETE RESTRICT)"
        )
    )
    await w["db"].execute(
        text("INSERT INTO qa_badge_reference VALUES (:id)"),
        {"id": uuid.UUID(row["recognition_level_id"])},
    )
    await w["db"].commit()
    await flows.call(w, "DELETE", "/badge-rules/" + row["id"], expected=409)
    assert await w["db"].get(RecognitionRule, uuid.UUID(row["id"]))
    file = await w["db"].get(File, artwork)
    await w["db"].refresh(file)
    assert not file.is_temporary and not file.deleted_at


async def test_unsafe_svg_upload_never_becomes_attachable(badges):
    w = badges
    file_id = await upload(
        w,
        b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',
        "image/svg+xml",
        expected=422,
    )
    file = await w["db"].get(File, file_id)
    await w["db"].refresh(file)
    assert file.status == FileStatus.REJECTED
    await flows.call(
        w, "POST", "/badge-rules", payload(badge_file_id=str(file_id)), expected=409
    )


async def test_badge_reader_gets_only_the_attached_image_not_generic_foreign_files(
    badges,
):
    w = badges
    file_id = await upload(w)
    row = await create(w, badge_file_id=str(file_id))
    role = Role(code="TEST_BADGE_READER", name="Badge reader")
    w["db"].add(role)
    await w["db"].flush()
    permission = await w["db"].scalar(
        select(Permission).where(Permission.code == "badge_rules.read")
    )
    w["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    w["db"].add(UserRole(user_id=w["users"]["volunteer"], role_id=role.id))
    await w["db"].commit()
    result = await flows.call(
        w, "GET", "/badge-rules/" + row["id"] + "/artwork-url", as_user="volunteer"
    )
    assert result["file_id"] == str(file_id)
    await flows.call(w, "GET", f"/files/{file_id}", as_user="volunteer", expected=404)
    await flows.call(
        w,
        "POST",
        "/badge-rules",
        payload(name="Unpermitted"),
        as_user="volunteer",
        expected=403,
    )
