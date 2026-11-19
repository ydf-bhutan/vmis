"""Combined event workflows against migrated PostgreSQL and private storage fakes."""

import base64
import io
import json
import uuid
import zipfile
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio
from PIL import Image
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.modules.coordinators.models.area_assignment import (
    AdministrativeAreaCoordinatorAssignment,
)
from app.modules.coordinators.models.organization_assignment import (
    OrganizationCoordinatorAssignment,
)
from app.modules.event_types.models import EventType
from app.modules.events.models import (
    Event,
    EventCertificateTemplateAsset,
    EventDzongkhag,
    EventOrganization,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.files.models import FileUploadSession
from app.modules.public_coordinators.models import PublicCoordinatorProfile
from app.modules.roles.models import Role, UserRole
from app.seeders.seed_bhutan_locations import seed as seed_geography
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def events(files_api, monkeypatch):
    await seed_geography(files_api[1])
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        db = workflow["db"]
        admin = await db.scalar(select(Role).where(Role.code == "ADMIN"))
        db.add(UserRole(user_id=workflow["users"]["admin"], role_id=admin.id))
        event_type = EventType(
            name=f"Community activity {uuid.uuid4()}", is_active=True
        )
        db.add(event_type)
        await db.commit()
        workflow["event_type"] = str(event_type.id)
        yield workflow


async def published_event(w):
    now = datetime.now(ZoneInfo("Asia/Thimphu"))
    draft = await flows.call(
        w,
        "POST",
        "/events",
        {
            "title": "Community learning session",
            "event_type_id": w["event_type"],
            "description": "<p>Learn and contribute together.</p>",
            "start_at": (now + timedelta(days=1)).isoformat(),
            "end_at": (now + timedelta(days=1, hours=2)).isoformat(),
            "registration_closes_at": (now + timedelta(hours=12)).isoformat(),
            "participation_format": "VIRTUAL",
            "meeting_platform": "GOOGLE_MEET",
            "meeting_link": "https://meet.google.com/abc-defg-hij",
            "capacity": 25,
            "service_hours": 2,
            "timezone_name": "Asia/Thimphu",
        },
        expected=201,
    )
    return await flows.call(w, "POST", f"/events/{draft['id']}/publish")


async def test_public_coordinator_publication_requires_live_appointment(events):
    w = events
    db = w["db"]
    owner = "other_applicant"
    user_id = w["users"][owner]
    role = await db.scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    org = await flows.organization(w, "Public coordinator school")
    assignment = OrganizationCoordinatorAssignment(
        user_id=user_id,
        organization_id=uuid.UUID(org["id"]),
        started_at=datetime.now(UTC),
        assigned_by_user_id=w["users"]["admin"],
        source="ADMIN_MANUAL",
    )
    db.add_all([UserRole(user_id=user_id, role_id=role.id), assignment])
    await db.commit()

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
        as_user=owner,
        expected=201,
    )
    upload_session_id = upload["upload_session_id"]
    session = await db.get(FileUploadSession, uuid.UUID(upload_session_id))
    w["storage"].put(
        "vmis-private",
        session.upload_object_key,
        image.getvalue(),
        "image/png",
        {"file-id": upload["file_id"]},
    )
    await flows.call(
        w, "POST", f"/files/uploads/{upload_session_id}/complete", as_user=owner
    )
    own_path = "/me/public-coordinator-profile"
    public_path = "/public/coordinators?dzongkhag=Thimphu"
    profile = await flows.call(
        w,
        "PUT",
        own_path,
        {
            "version": 0,
            "introduction": "I support volunteer projects.",
            "portrait_file_id": upload["file_id"],
        },
        as_user=owner,
    )
    submitted = await flows.call(
        w, "POST", f"{own_path}/submit", {"version": profile["version"]}, as_user=owner
    )
    assert await flows.call(w, "GET", public_path, as_user="anonymous") == []
    await flows.call(
        w,
        "POST",
        f"/admin/public-coordinators/{user_id}/review",
        {"version": submitted["version"], "action": "publish"},
    )
    rows = await flows.call(w, "GET", public_path, as_user="anonymous")
    assert len(rows) == 1
    assert rows[0]["assignments"][0]["organization"] == org["name"]
    options = await flows.call(
        w, "GET", "/public/coordinators/options", as_user="anonymous"
    )
    assert org["name"] in options["organizations"]
    portrait = f"/public/coordinators/{rows[0]['id']}/portrait"
    assert (await flows.call(w, "GET", portrait, as_user="anonymous"))["download_url"]

    with pytest.raises(IntegrityError, match="fk_public_coordinator_published"):
        async with db.begin_nested():
            db.add(
                PublicCoordinatorProfile(
                    user_id=w["users"]["applicant"],
                    published_revision_id=uuid.UUID(submitted["draft"]["id"]),
                )
            )
            await db.flush()

    await db.execute(
        update(OrganizationCoordinatorAssignment)
        .where(OrganizationCoordinatorAssignment.user_id == user_id)
        .values(is_active=False, ended_at=datetime.now(UTC))
    )
    await db.commit()
    assert await flows.call(w, "GET", public_path, as_user="anonymous") == []
    await flows.call(w, "GET", portrait, as_user="anonymous", expected=404)


async def test_publish_calendar_and_private_management(events):
    w = events
    event = await published_event(w)
    assert event["status"] == "OPEN"
    assert event["timezone_name"] == "Asia/Thimphu"
    await flows.call(
        w,
        "GET",
        f"/events/{event['id']}/participants",
        as_user="volunteer",
        expected=403,
    )
    now = datetime.now(UTC)
    await flows.call(
        w,
        "GET",
        "/events/calendar?"
        + urlencode(
            {
                "range_start": (now - timedelta(days=1)).isoformat(),
                "range_end": (now + timedelta(days=3)).isoformat(),
            }
        ),
    )
    await flows.call(
        w,
        "PUT",
        f"/events/{event['id']}/report",
        {"event_summary": "Not finished", "results_challenges": "Not finished"},
        expected=409,
    )


async def test_session_attendance_rejects_registration_for_another_event(events):
    first = await published_event(events)
    second = await published_event(events)
    db = events["db"]
    start = datetime.now(UTC)
    session = EventSession(
        event_id=uuid.UUID(first["id"]),
        session_order=0,
        session_date=start.date(),
        start_at=start,
        end_at=start + timedelta(hours=1),
        service_hours=1,
    )
    registration = EventRegistration(
        event_id=uuid.UUID(second["id"]), volunteer_user_id=events["users"]["volunteer"]
    )
    db.add_all([session, registration])
    await db.flush()
    with pytest.raises(
        IntegrityError, match="fk_session_attendance_registration_event"
    ):
        async with db.begin_nested():
            db.add(
                EventSessionAttendance(
                    event_id=session.event_id,
                    event_session_id=session.id,
                    registration_id=registration.id,
                )
            )
            await db.flush()


async def test_shortlist_owner_scope_and_membership(events):
    w = events
    root = "/volunteer-shortlists"
    row = await flows.call(w, "POST", root, {"name": "Community event"}, expected=201)
    path = f"{root}/{row['id']}"
    volunteer_id = str(w["users"]["volunteer"])
    payload = {"version": row["version"], "volunteer_ids": [volunteer_id, volunteer_id]}
    added = await flows.call(w, "POST", f"{path}/volunteers/add", payload)
    assert added["volunteer_count"] == 1
    await flows.call(w, "POST", f"{path}/volunteers/add", payload, expected=409)
    await flows.call(w, "GET", path, as_user="volunteer", expected=403)
    listed = await flows.call(w, "GET", root)
    assert any(
        item["id"] == row["id"] and item["volunteer_count"] == 1 for item in listed
    )


async def test_cluster_dzongkhag_admin_report_handoff(events):
    w = events
    db = w["db"]
    cluster_id = w["users"]["other_volunteer"]
    dzongkhag_id = w["users"]["other_applicant"]
    cluster_role = await db.scalar(
        select(Role).where(Role.code == "CLUSTER_COORDINATOR")
    )
    dzongkhag_role = await db.scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    db.add_all(
        [
            UserRole(user_id=cluster_id, role_id=cluster_role.id),
            UserRole(user_id=dzongkhag_id, role_id=dzongkhag_role.id),
            OrganizationCoordinatorAssignment(
                user_id=cluster_id,
                organization_id=uuid.UUID((await flows.organization(w))["id"]),
                started_at=datetime.now(UTC),
                assigned_by_user_id=w["users"]["admin"],
                source="ADMIN_MANUAL",
            ),
            AdministrativeAreaCoordinatorAssignment(
                user_id=dzongkhag_id,
                administrative_area_id=uuid.UUID(w["area"]),
                started_at=datetime.now(UTC),
                assigned_by_user_id=w["users"]["admin"],
                source="ADMIN_MANUAL",
            ),
        ]
    )
    await db.flush()
    assignment = await db.scalar(
        select(OrganizationCoordinatorAssignment).where(
            OrganizationCoordinatorAssignment.user_id == cluster_id
        )
    )
    published = await published_event(w)
    event = await db.get(Event, uuid.UUID(published["id"]))
    now = datetime.now(UTC)
    event.created_by_user_id = cluster_id
    event.start_at = now - timedelta(days=1)
    event.end_at = now - timedelta(hours=1)
    event.registration_closes_at = now - timedelta(days=2)
    event.completed_at = now
    event.status = "COMPLETED"
    db.add_all(
        [
            EventOrganization(
                event_id=event.id, organization_id=assignment.organization_id
            ),
            EventDzongkhag(event_id=event.id, dzongkhag_id=uuid.UUID(w["area"])),
            EventRegistration(
                event_id=event.id, volunteer_user_id=w["users"]["volunteer"]
            ),
        ]
    )
    await db.commit()
    school_rows = await flows.call(
        w,
        "GET",
        "/admin/reports/schools?search=Workflow+Organization",
    )
    assert any(row["primary"] == "Workflow Organization" for row in school_rows)
    period_filter = event.start_at.date().isoformat()
    school_overview = await flows.call(
        w,
        "GET",
        f"/admin/reports/overview?date_from={period_filter}&date_to={period_filter}",
    )
    assert any(
        row["label"] == "Workflow Organization" and row["value"] == 0
        for row in school_overview["school_attendance_rates"]
    )
    school_docx = await w["client"].get(
        "/api/v1/admin/reports/export/schools.docx?search=Workflow+Organization",
        headers=w["headers"]["admin"],
    )
    assert school_docx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(school_docx.content)) as document:
        assert b"Workflow Organization" in document.read("word/document.xml")
    draft = await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "Draft for review.",
            "results_challenges": "Draft outcome notes.",
            "workflow_action": "SAVE_DRAFT",
        },
        as_user="other_volunteer",
    )
    assert draft["status"] == "DRAFT"
    deleted_draft = await w["client"].delete(
        f"/api/v1/events/{event.id}/report",
        headers=w["headers"]["other_volunteer"],
    )
    assert deleted_draft.status_code == 204
    report = await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "Participants completed the activity.",
        },
        as_user="other_volunteer",
    )
    assert report["status"] == "SUBMITTED"
    assert report["workflow_stage"] == "DZONGKHAG_REVIEW"
    transition_path = f"/admin/reports/{report['id']}/transition"
    returned = await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "RETURN", "comment": "Add the outcome evidence."},
        as_user="other_applicant",
    )
    assert returned["status"] == "RETURNED"
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "Participants completed the activity with verified attendance.",
        },
        as_user="other_volunteer",
    )
    await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "FORWARD"},
        as_user="other_applicant",
    )
    returned_again = await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "RETURN", "comment": "Clarify the final outcome."},
    )
    assert returned_again["status"] == "RETURNED"
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "The final outcome was documented and checked.",
        },
        as_user="other_volunteer",
    )
    approved = await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "APPROVE"},
    )
    assert approved["status"] == "APPROVED"

    period = event.start_at.date().isoformat()
    preview = await flows.call(
        w,
        "GET",
        f"/admin/reports/consolidated/preview?dzongkhag_id={w['area']}&date_from={period}&date_to={period}",
        as_user="other_applicant",
    )
    assert preview["stats"]["source_reports"] == 1
    consolidated = await flows.call(
        w,
        "POST",
        "/admin/reports/consolidated",
        {
            "dzongkhag_id": w["area"],
            "title": "Thimphu monthly report",
            "date_from": period,
            "date_to": period,
            "activities": "Schools completed the activity.",
            "achievements": "The outcomes were documented.",
            "challenges": "No unresolved challenges recorded.",
            "recommendations": "Continue tracking participation.",
            "remarks": "Based on accepted Cluster report submissions.",
            "workflow_action": "SUBMIT",
        },
        as_user="other_applicant",
    )
    assert consolidated["status"] == "SUBMITTED"
    reviewed = await flows.call(
        w,
        "POST",
        f"/admin/reports/consolidated/{consolidated['id']}/transition",
        {"action": "RETURN", "comment": "Add an improvement action."},
    )
    assert reviewed["status"] == "RETURNED"
    corrected = await flows.call(
        w,
        "PUT",
        f"/admin/reports/consolidated/{consolidated['id']}",
        {
            "dzongkhag_id": w["area"],
            "title": "Thimphu monthly report",
            "date_from": period,
            "date_to": period,
            "activities": "Schools completed the activity.",
            "achievements": "The outcomes were documented.",
            "challenges": "No unresolved challenges recorded.",
            "recommendations": "Track attendance and provide follow-up support.",
            "remarks": "Corrected after Administrator feedback.",
            "workflow_action": "SUBMIT",
        },
        as_user="other_applicant",
    )
    assert corrected["status"] == "SUBMITTED"
    accepted = await flows.call(
        w,
        "POST",
        f"/admin/reports/consolidated/{consolidated['id']}/transition",
        {"action": "APPROVE"},
    )
    assert accepted["status"] == "APPROVED"


async def test_attendance_feedback_report_and_certificate(events, monkeypatch):
    w = events
    published = await published_event(w)
    db = w["db"]
    event = await db.get(Event, uuid.UUID(published["id"]))
    now = datetime.now(UTC)
    event.start_at = now - timedelta(hours=1)
    event.end_at = now + timedelta(hours=1)
    event.registration_closes_at = now - timedelta(hours=2)
    registration = EventRegistration(
        event_id=event.id, volunteer_user_id=w["users"]["volunteer"]
    )
    db.add(registration)
    await db.commit()
    for action in ["CHECK_IN", "CHECK_OUT"]:
        scanned = await flows.call(
            w,
            "POST",
            "/events/attendance/scan",
            {
                "qr_payload": json.dumps(
                    {
                        "type": "VMIS_EVENT_ATTENDANCE",
                        "version": 1,
                        "event_id": str(event.id),
                        "action": action,
                    }
                )
            },
            as_user="volunteer",
        )
        assert scanned["attendance_status"] == "PRESENT"
    event.end_at = datetime.now(UTC) - timedelta(seconds=1)
    await db.commit()
    from app.modules.service_hours.models import ServiceHourRecord

    hours_record = await db.scalar(
        select(ServiceHourRecord).where(
            ServiceHourRecord.registration_id == registration.id
        )
    )
    assert hours_record.status == "VERIFIED" and hours_record.hours == 2
    progress = await flows.call(w, "GET", "/me/service-hours", as_user="volunteer")
    assert float(progress["verified_hours"]) == 2
    with pytest.raises(IntegrityError, match="fk_service_hour_registration_identity"):
        async with db.begin_nested():
            await db.execute(
                update(ServiceHourRecord)
                .where(ServiceHourRecord.id == hours_record.id)
                .values(volunteer_user_id=w["users"]["other_volunteer"])
            )
    event.feedback_questions = [
        {
            "id": f"00000000-0000-4000-8000-00000000000{i}",
            "prompt": prompt,
            "response_type": "RATING",
            "required": True,
            "options": [],
            "rating_max": 5,
        }
        for i, prompt in enumerate(
            ["Overall", "Organization", "Relevance", "Safety"], 1
        )
    ]
    await db.commit()
    feedback = {
        "overall_rating": 4,
        "organization_rating": 4,
        "relevance_rating": 5,
        "safety_rating": 5,
        "content": "Helpful session",
    }
    await flows.call(
        w, "PUT", f"/events/{event.id}/feedback/me", feedback, as_user="volunteer"
    )
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/feedback/me",
        feedback,
        as_user="volunteer",
        expected=409,
    )
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/feedback/me",
        feedback,
        as_user="other_volunteer",
        expected=403,
    )
    summary = await flows.call(w, "GET", f"/events/{event.id}/feedback/summary")
    assert (
        summary["total_responses"] == 1
        and summary["ratings"]["00000000-0000-4000-8000-000000000001"]["average"] == 4
    )
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "<p>Participants learned together.</p>",
            "results_challenges": "<p>The activity met its objectives.</p>",
            "funds_received": "100.00",
            "expenditure": "75.00",
        },
    )
    reports = await flows.call(w, "GET", "/events/reports")
    assert any(row["event_id"] == str(event.id) for row in reports)
    exported = await w["client"].get(
        f"/api/v1/events/{event.id}/report/export", headers=w["headers"]["admin"]
    )
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as document:
        assert b"Participants learned together" in document.read("word/document.xml")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from pydantic import SecretStr

    w["settings"].certificate_signing_private_key_pem = SecretStr(
        Ed25519PrivateKey.generate()
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )
    from app.modules.events.services import certificate_issuance, certificate_signing

    monkeypatch.setattr(certificate_issuance, "get_settings", lambda: w["settings"])
    monkeypatch.setattr(certificate_signing, "get_settings", lambda: w["settings"])
    await flows.call(w, "POST", f"/events/{event.id}/certificates/issue")
    certificate = await flows.call(
        w, "GET", f"/events/{event.id}/certificate/me", as_user="volunteer"
    )
    assert certificate["event_id"] == str(event.id) and certificate[
        "certificate_number"
    ].startswith("VOL-")
    await db.refresh(event)
    assert event.certificate_template_version_id is not None
    from app.modules.events.models import EventCertificate

    issued = await db.scalar(
        select(EventCertificate).where(
            EventCertificate.registration_id == registration.id
        )
    )
    skills = await flows.call(
        w,
        "GET",
        f"/admin/reports/skills?date_from={now.date().isoformat()}&date_to={now.date().isoformat()}",
    )
    assert any(row["id"] == str(issued.id) for row in skills)
    overview = await flows.call(
        w,
        "GET",
        f"/admin/reports/overview?date_from={now.date().isoformat()}&date_to={now.date().isoformat()}",
    )
    assert "verified_achievements" in overview
    assert "verified_achievement_trends" in overview
    assert "school_attendance_rates" in overview
    report = await flows.call(
        w,
        "POST",
        "/admin/reports/system",
        {
            "title": "Integration system report",
            "period": "monthly",
            "date_from": now.date().isoformat(),
            "date_to": now.date().isoformat(),
            "conclusions": "The event generated one issued certificate.",
        },
        expected=200,
    )
    docx = await w["client"].get(
        f"/api/v1/admin/reports/system/{report['id']}/export.docx",
        headers=w["headers"]["admin"],
    )
    assert docx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(docx.content)) as document:
        assert b"Integration system report" in document.read("word/document.xml")
    updated = await flows.call(
        w,
        "PUT",
        f"/admin/reports/system/{report['id']}",
        {
            "title": "Updated system report",
            "period": "monthly",
            "date_from": now.date().isoformat(),
            "date_to": now.date().isoformat(),
            "conclusions": "Analysis updated using the source records.",
        },
    )
    assert updated["title"] == "Updated system report"
    removed = await w["client"].delete(
        f"/api/v1/admin/reports/system/{report['id']}",
        headers=w["headers"]["admin"],
    )
    assert removed.status_code == 204
    with pytest.raises(IntegrityError, match="fk_certificate_registration_identity"):
        async with db.begin_nested():
            await db.execute(
                update(EventCertificate)
                .where(EventCertificate.id == issued.id)
                .values(volunteer_user_id=w["users"]["other_volunteer"])
            )
    verification = await w["client"].get(
        f"/api/v1/events/certificates/{issued.id}/verify"
    )
    assert verification.status_code == 200
    assert verification.json()["data"]["status"] == "VALID"
    assert "cid_hash" not in verification.json()["data"]
    identity = await w["client"].post(
        f"/api/v1/events/certificates/{issued.id}/verify-cid",
        json={"cid": "12345678901"},
    )
    assert identity.status_code == 401
    await flows.call(
        w,
        "POST",
        f"/events/certificates/{issued.id}/revoke",
        {"reason": "Correcting the issued certificate"},
        as_user="volunteer",
        expected=403,
    )
    await flows.call(
        w,
        "POST",
        f"/events/certificates/{issued.id}/revoke",
        {"reason": "Correcting the issued certificate"},
    )
    verification = await w["client"].get(
        f"/api/v1/events/certificates/{issued.id}/verify"
    )
    assert verification.json()["data"]["status"] == "REVOKED"


async def test_certificate_image_references_are_retained_and_authorized(events):
    w = events
    image = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(image, format="PNG")
    content = image.getvalue()
    upload = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "certificate-mark.png",
            "content_type": "image/png",
            "size_bytes": len(content),
            "purpose": "GENERAL_PRIVATE_IMAGE",
        },
        expected=201,
    )
    session = await w["db"].get(
        FileUploadSession, uuid.UUID(upload["upload_session_id"])
    )
    w["storage"].put(
        "vmis-private",
        session.upload_object_key,
        content,
        "image/png",
        {"file-id": upload["file_id"]},
    )
    await flows.call(
        w, "POST", f"/files/uploads/{upload['upload_session_id']}/complete"
    )
    template = await flows.call(
        w,
        "POST",
        "/events/certificate-templates",
        {
            "template_name": "Community template",
            "brand_label": "VMIS",
            "certificate_title": "Participation",
            "intro_text": "This certifies that",
            "participation_text": "participated in",
            "accent_color": "#C2410C",
            "orientation": "LANDSCAPE",
            "text_color": "#29231F",
            "font_family": "SERIF",
            "signature_blocks": [
                {
                    "name": "Coordinator",
                    "title": "Programme coordinator",
                    "image_data": "data:image/png;base64,"
                    + base64.b64encode(content).decode("ascii"),
                }
            ],
            "layout_json": {
                "orientation": "LANDSCAPE",
                "elements": [
                    {
                        "id": "mark",
                        "type": "image",
                        "file_id": upload["file_id"],
                        "x": 0.1,
                        "y": 0.1,
                        "width": 0.2,
                        "height": 0.2,
                    }
                ],
            },
        },
        expected=201,
    )
    asset = await w["db"].get(
        EventCertificateTemplateAsset,
        (uuid.UUID(template["id"]), uuid.UUID(upload["file_id"])),
    )
    assert asset is not None
    path = f"/api/v1/events/certificate-templates/{template['id']}/assets/{upload['file_id']}"
    response = await w["client"].get(path, headers=w["headers"]["admin"])
    assert response.status_code == 200 and response.content == content
    denied = await w["client"].get(path, headers=w["headers"]["volunteer"])
    assert denied.status_code == 403
