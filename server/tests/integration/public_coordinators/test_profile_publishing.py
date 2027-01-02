"""Public coordinator cards: direct publishing, reviewer edits and notifications."""

import io
import uuid
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from PIL import Image
from sqlalchemy import select

from app.modules.audit.models import AuditLog
from app.modules.audit.services.ingestion import drain_batch
from app.modules.coordinators.models.organization_assignment import (
    OrganizationCoordinatorAssignment,
)
from app.modules.emails.models import EmailJob
from app.modules.files.models import FileUploadSession
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.notifications.services.dispatch import dispatch_batch
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import assign_account_role
from tests.support import onboarding as flows

pytestmark = flows.pytestmark

OWN = "/me/public-coordinator-profile"


@pytest_asyncio.fixture
async def directory(files_api, monkeypatch):
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        db = workflow["db"]
        user_id = workflow["users"]["other_applicant"]
        role = await db.scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
        org = await flows.organization(workflow, "Directory card school")
        await assign_account_role(db, user_id, role)
        db.add(
            OrganizationCoordinatorAssignment(
                user_id=user_id,
                organization_id=uuid.UUID(org["id"]),
                started_at=datetime.now(UTC),
                assigned_by_user_id=workflow["users"]["admin"],
                source="ADMIN_MANUAL",
            )
        )
        await db.commit()
        workflow["coordinator"] = user_id
        yield workflow


async def portrait(w, as_user):
    image = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(image, format="PNG")
    upload = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "portrait.png",
            "content_type": "image/png",
            "size_bytes": len(image.getvalue()),
            "purpose": "COORDINATOR_PUBLIC_PORTRAIT",
        },
        as_user=as_user,
        expected=201,
    )
    session = await w["db"].get(
        FileUploadSession, uuid.UUID(upload["upload_session_id"])
    )
    w["storage"].put(
        "vmis-private",
        session.upload_object_key,
        image.getvalue(),
        "image/png",
        {"file-id": upload["file_id"]},
    )
    await flows.call(
        w,
        "POST",
        f"/files/uploads/{upload['upload_session_id']}/complete",
        as_user=as_user,
    )
    return upload["file_id"]


async def messages(w, kind):
    return list(
        await w["db"].scalars(
            select(NotificationMessage).where(NotificationMessage.type == kind)
        )
    )


async def test_reviewer_adds_and_publishes_a_card_directly(directory):
    w = directory
    admin_path = f"/admin/public-coordinators/{w['coordinator']}"
    file_id = await portrait(w, "admin")
    saved = await flows.call(
        w,
        "PUT",
        admin_path,
        {
            "version": 0,
            "introduction": "I lead school clubs.",
            "portrait_file_id": file_id,
        },
    )
    assert saved["review_status"] == "DRAFT"
    # Only reviewers may publish directly; coordinators have no such action.
    await flows.call(
        w,
        "POST",
        f"{admin_path}/publish",
        {"version": saved["version"]},
        as_user="applicant",
        expected=403,
    )
    await flows.call(
        w,
        "POST",
        f"{OWN}/publish",
        {"version": saved["version"]},
        as_user="other_applicant",
        expected=422,
    )
    published = await flows.call(
        w, "POST", f"{admin_path}/publish", {"version": saved["version"]}
    )
    assert published["visibility"] == "PUBLISHED"
    assert published["review_status"] == "APPROVED"
    assert published["history"][0]["action"] == "DIRECT_PUBLISH"
    rows = await flows.call(w, "GET", "/public/coordinators", as_user="anonymous")
    assert [row["introduction"] for row in rows] == ["I lead school clubs."]
    await flows.call(
        w,
        "POST",
        f"{admin_path}/publish",
        {"version": published["version"]},
        expected=409,
    )
    [sent] = await messages(w, "PUBLIC_COORDINATOR_PROFILE_PUBLISH_DIRECT")
    assert sent.action_path == "/dashboard/my-public-coordinator-profile"


async def test_reviewer_edits_keep_a_submission_awaiting_review(directory):
    w = directory
    admin_path = f"/admin/public-coordinators/{w['coordinator']}"
    file_id = await portrait(w, "other_applicant")
    draft = await flows.call(
        w,
        "PUT",
        OWN,
        {"version": 0, "introduction": "I run clubs.", "portrait_file_id": file_id},
        as_user="other_applicant",
    )
    submitted = await flows.call(
        w,
        "POST",
        f"{OWN}/submit",
        {"version": draft["version"]},
        as_user="other_applicant",
    )
    await dispatch_batch(w["db"], w["settings"])
    [request] = await messages(w, "public_profile.REVIEW_REQUIRED")
    assert "submitted a public coordinator profile." in request.body
    assert request.action_path == (
        f"/dashboard/coordinators/public-profiles/{w['coordinator']}?preview=1"
    )
    [job] = await w["db"].scalars(
        select(EmailJob).where(EmailJob.recipient_user_id == w["users"]["admin"])
    )
    assert job.template_name == "REVIEW_DIGEST"
    corrected = await flows.call(
        w,
        "PUT",
        admin_path,
        {
            "version": submitted["version"],
            "introduction": "I run the school volunteer clubs.",
            "portrait_file_id": file_id,
        },
    )
    assert corrected["review_status"] == "PENDING"
    approved = await flows.call(
        w,
        "POST",
        f"{admin_path}/review",
        {"version": corrected["version"], "action": "publish"},
    )
    assert approved["visibility"] == "PUBLISHED"
    assert approved["published"]["introduction"] == "I run the school volunteer clubs."
    assert await messages(w, "PUBLIC_COORDINATOR_PROFILE_PUBLISH")
    # Publishing clears the request for every reviewer, even after corrections.
    read = list(
        await w["db"].scalars(
            select(NotificationReceipt.read_at).where(
                NotificationReceipt.message_id == request.id
            )
        )
    )
    assert read and all(read)

    # The coordinator's own edits still withdraw a submission.
    edited = await flows.call(
        w,
        "PUT",
        OWN,
        {
            "version": approved["version"],
            "introduction": "I coordinate clubs.",
            "portrait_file_id": file_id,
        },
        as_user="other_applicant",
    )
    resubmitted = await flows.call(
        w,
        "POST",
        f"{OWN}/submit",
        {"version": edited["version"]},
        as_user="other_applicant",
    )
    withdrawn = await flows.call(
        w,
        "PUT",
        OWN,
        {
            "version": resubmitted["version"],
            "introduction": "I coordinate school clubs.",
            "portrait_file_id": file_id,
        },
        as_user="other_applicant",
    )
    assert withdrawn["review_status"] == "DRAFT"


async def test_profile_transitions_are_audited_without_profile_text(directory):
    w = directory
    admin_path = f"/admin/public-coordinators/{w['coordinator']}"
    file_id = await portrait(w, "other_applicant")
    row = await flows.call(
        w,
        "PUT",
        OWN,
        {"version": 0, "introduction": "Private intro", "portrait_file_id": file_id},
        as_user="other_applicant",
    )

    async def submit(version):
        return await flows.call(
            w,
            "POST",
            f"{OWN}/submit",
            {"version": version},
            as_user="other_applicant",
        )

    for action in ("request-changes", "reject", "publish"):
        row = await submit(row["version"])
        row = await flows.call(
            w,
            "POST",
            f"{admin_path}/review",
            {
                "version": row["version"],
                "action": action,
                "feedback": "Private feedback",
            },
        )
    row = await flows.call(w, "POST", f"{admin_path}/hide", {"version": row["version"]})
    row = await flows.call(
        w, "POST", f"{admin_path}/publish", {"version": row["version"]}
    )
    # A stale request changes nothing and leaves no success evidence.
    await flows.call(w, "POST", f"{admin_path}/hide", {"version": 0}, expected=409)

    await w["db"].commit()
    await drain_batch(w["db"])
    logs = list(
        await w["db"].scalars(
            select(AuditLog)
            .where(
                AuditLog.entity_type == "public_coordinator_profile",
                AuditLog.entity_id == w["coordinator"],
            )
            .order_by(AuditLog.created_at)
        )
    )
    assert [log.action for log in logs] == [
        "SAVED",
        "SUBMITTED",
        "CHANGES_REQUESTED",
        "SUBMITTED",
        "REJECTED",
        "SUBMITTED",
        "PUBLISHED",
        "UNPUBLISHED",
        "PUBLISHED_DIRECTLY",
    ]
    assert logs[0].changes["changed_fields"] == ["introduction", "portrait_file_id"]
    published = logs[6]
    assert published.changes["before"]["status"] == "PENDING"
    assert published.changes["before"]["is_published"] is False
    assert published.changes["after"]["status"] == "APPROVED"
    assert published.changes["after"]["is_published"] is True
    assert logs[7].changes["after"]["is_published"] is False
    assert logs[-1].changes["after"]["version"] == row["version"]
    assert published.actor_user_id == w["users"]["admin"]
    for log in logs:
        assert log.target_snapshot["name"] == "other_applicant Test"
        assert "Private" not in str(log.changes)


async def test_profile_change_rolls_back_when_evidence_cannot_be_staged(
    directory, monkeypatch
):
    from app.modules.public_coordinators.services import public_coordinators as services

    w = directory

    async def fail(*args, **kwargs):
        raise RuntimeError("Injected audit failure")

    with monkeypatch.context() as patched:
        patched.setattr(services, "capture", fail)
        with pytest.raises(RuntimeError):
            await flows.call(
                w,
                "PUT",
                OWN,
                {"version": 0, "introduction": "Unrecorded"},
                as_user="other_applicant",
            )
    current = await flows.call(w, "GET", OWN, as_user="other_applicant")
    assert current["version"] == 0 and current["draft"] is None
