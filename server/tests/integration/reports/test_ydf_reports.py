import json
import uuid
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import get_settings
from app.modules.assistant.models import AssistantSettings
from app.modules.assistant.services.conversations import ReplayAccess
from app.modules.audit.models import AuditOutbox
from app.modules.auth.services.security import create_access_token
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    OrganizationCoordinatorAssignment,
)
from app.modules.event_types.models import EventType
from app.modules.events.models import Event, EventRegistration, EventReport
from app.modules.events.models.event import (
    EventDzongkhag,
    EventOrganization,
    EventSession,
    EventSessionAttendance,
)
from app.modules.files.constants import FileStatus, FileVisibility, ScanStatus
from app.modules.files.models import File
from app.modules.files.routers.dependencies import get_file_service
from app.modules.locations.models import Country, Location, LocationType
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationType,
)
from app.modules.reports import vimo
from app.modules.reports.assistant import ReportAccess, read_reporting_evidence
from app.modules.reports.assistant_schemas import ReportContext, ReportQuestion
from app.modules.reports.scope import report_scope
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus
from app.modules.volunteer_shortlists import services as shortlist_service
from app.modules.volunteer_shortlists.schemas import ShortlistCreate


def actor_for(user, role):
    return WorkflowActor(user.id, frozenset({"reports.read"}), frozenset({role}), True)


@pytest.mark.asyncio
async def test_ydf_report_endpoints_work_with_live_assignments_and_disposable_postgres(
    db_session, api_client, monkeypatch, subtests
):
    from app.main import app

    token = uuid.uuid4().hex[:8]
    before = datetime(2025, 12, 1, tzinfo=UTC)
    event_time = datetime(2026, 1, 5, tzinfo=UTC)

    def user(label, enrolled=None):
        return User(
            username=f"{label}_{token}",
            email=f"{label}_{token}@example.com",
            password_hash="fixture",
            status=UserStatus.ACTIVE,
            email_verified_at=before,
            volunteer_enrolled_at=enrolled,
        )

    school_coordinator = user("school")
    district_coordinator = user("district")
    admin = user("administrator")
    volunteer = user("volunteer", event_time)
    previous = user("previous", before)
    country = Country(name=f"Country {token}", structured_locations_enabled=True)
    org_type = OrganizationType(name=f"School {token}", code=f"SCHOOL_{token.upper()}")
    event_type = EventType(name=f"Activity {token}")
    db_session.add_all(
        [
            country,
            org_type,
            event_type,
            school_coordinator,
            district_coordinator,
            admin,
            volunteer,
            previous,
        ]
    )
    await db_session.flush()
    loc_type = LocationType(
        country_id=country.id,
        code="FIXTURE_AREA",
        name="Area",
        category="ADMINISTRATIVE",
        level_order=1,
    )
    db_session.add(loc_type)
    await db_session.flush()
    district = Location(
        country_id=country.id, location_type_id=loc_type.id, name=f"District {token}"
    )
    db_session.add(district)
    await db_session.flush()
    school = Organization(
        name=f"School {token}",
        organization_type_id=org_type.id,
        country_id=country.id,
        location_id=district.id,
    )
    outside = Organization(
        name=f"Out of scope {token}", organization_type_id=org_type.id
    )
    db_session.add_all([school, outside])
    await db_session.flush()
    for person, code in [
        (school_coordinator, "CLUSTER_COORDINATOR"),
        (district_coordinator, "DZONGKHAG_COORDINATOR"),
    ]:
        role = await db_session.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(code=code, name=code, is_system_role=True)
            db_session.add(role)
            await db_session.flush()
        db_session.add(UserRole(user_id=person.id, role_id=role.id))
    db_session.add_all(
        [
            OrganizationCoordinatorAssignment(
                user_id=school_coordinator.id,
                organization_id=school.id,
                started_at=event_time,
            ),
            AdministrativeAreaCoordinatorAssignment(
                user_id=district_coordinator.id,
                administrative_area_id=district.id,
                started_at=before,
            ),
            OrganizationMembership(
                user_id=volunteer.id,
                organization_id=school.id,
                status="ACTIVE",
                joined_at=event_time,
            ),
            OrganizationMembership(
                user_id=previous.id,
                organization_id=school.id,
                status="ACTIVE",
                joined_at=before,
            ),
        ]
    )
    event = Event(
        title="Test school activity",
        created_by_user_id=school_coordinator.id,
        event_type_id=event_type.id,
        status="COMPLETED",
        start_at=event_time,
        end_at=event_time + timedelta(hours=1),
        attendance_finalized_at=event_time + timedelta(hours=2),
    )
    db_session.add(event)
    await db_session.flush()
    db_session.add_all(
        [
            EventOrganization(event_id=event.id, organization_id=school.id),
            EventRegistration(
                event_id=event.id,
                volunteer_user_id=volunteer.id,
                attendance_status="PRESENT",
            ),
            EventRegistration(
                event_id=event.id,
                volunteer_user_id=previous.id,
                attendance_status="PRESENT",
                attendance_review_required=True,
            ),
            EventReport(
                event_id=event.id,
                submitted_by_user_id=school_coordinator.id,
                event_summary="Community session",
                results_challenges="",
                activity_key_outcomes="Prepared prototypes",
            ),
        ]
    )
    await db_session.flush()
    registration = await db_session.scalar(
        select(EventRegistration).where(
            EventRegistration.event_id == event.id,
            EventRegistration.volunteer_user_id == volunteer.id,
        )
    )
    assert registration is not None
    session = EventSession(
        event_id=event.id,
        session_order=1,
        session_date=event_time.date(),
        start_at=event_time,
        end_at=event_time + timedelta(hours=1),
        service_hours=1,
    )
    db_session.add(session)
    await db_session.flush()
    db_session.add(
        EventSessionAttendance(
            event_session_id=session.id,
            event_id=event.id,
            registration_id=registration.id,
            attendance_status="PRESENT",
        )
    )
    await db_session.flush()

    actor = WorkflowActor(
        school_coordinator.id,
        frozenset(
            {
                "reports.read",
                "assistant.reporting.use",
                "volunteers.read_all",
                "assistant.shortlisting.use",
            }
        ),
        frozenset({"CLUSTER_COORDINATOR"}),
        True,
    )
    reporting = ReportAccess(actor, report_scope(actor))
    school_name = school.name
    reviewer = actor_for(district_coordinator, "DZONGKHAG_COORDINATOR")
    final_reviewer = actor_for(admin, "ADMIN")
    event_id = str(event.id)
    outside_id = str(outside.id)
    event_type_id = event_type.id
    district_id = district.id
    app.dependency_overrides[get_actor] = lambda: actor
    root = "/api/v1/admin/reports"
    period = {
        "organization_id": str(school.id),
        "date_from": "2026-01-01",
        "date_to": "2026-01-31",
    }
    month = {"organization_id": str(school.id), "month": "2026-01-01"}
    denied = await api_client.get(
        f"{root}/yvia-period", params={**period, "organization_id": outside_id}
    )
    assert denied.status_code == 404
    preview = await api_client.get(f"{root}/yvia-period", params=period)
    assert preview.status_code == 200, preview.text
    evidence = preview.json()["data"]["evidence"]
    assert len(evidence["activities"]) == 1
    assert evidence["activities"][0]["total"] == 1
    assert evidence["new_volunteers"] == 1 and evidence["cumulative_volunteers"] == 2
    assert evidence["new_coordinators"] == 1
    programme = "/api/v1/programme-reports"
    response = await api_client.get(f"{programme}/analytics", params=period)
    assert response.status_code == 200, response.text
    analytics = response.json()["data"]
    assert analytics["completed_events"] == analytics["unique_volunteers"] == 1
    assert (analytics["present"], analytics["absent"], analytics["pending_review"]) == (
        1,
        0,
        1,
    )
    assert analytics["events"][0]["confirmed"] == 2
    response = await api_client.post(
        f"{programme}/session-evidence", params=month, json={"events": [event_id]}
    )
    assert response.status_code == 200, response.text
    session_totals = response.json()["data"]
    assert session_totals["youth_engaged"] == session_totals["session_count"] == 1
    monkeypatch.setattr(
        vimo, "active_provider", AsyncMock(return_value=(SimpleNamespace(), None))
    )

    async def fake_provider(_config, messages, _client, **_kwargs):
        facts = json.loads(messages[0].content)
        assert facts["verified_attendance_records_from_submitted_activities"] == 1
        assert "Test school activity" not in messages[0].content
        yield '{"overview":"One reported activity recorded one verified attendance."}'

    monkeypatch.setattr(vimo, "stream_text", fake_provider)
    monkeypatch.setattr(vimo.admission, "provider_slot", lambda *_: nullcontext())
    db_session.add(
        AssistantSettings(
            id=1,
            provider="ollama",
            model="fixture",
            enabled=True,
            daily_request_limit=1,
        )
    )
    await db_session.flush()
    token = create_access_token(school_coordinator.id, get_settings(), auth_version=0)
    draft = await api_client.post(
        f"{root}/yvia-period/draft-overview",
        params=period,
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": str(uuid.uuid4()),
        },
    )
    assert draft.status_code == 200, draft.text
    assert draft.json()["data"]["overview"].startswith("One reported activity")
    rejected = await api_client.post(
        f"{root}/yvia-period/draft-overview",
        params=period,
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": str(uuid.uuid4()),
        },
    )
    assert rejected.status_code == 429
    assert rejected.json()["detail"]["code"] == "vimo_daily_quota"
    await db_session.rollback()
    with subtests.test(msg="Shared shortlist quota"):
        shortlist = await shortlist_service.create(
            db_session, actor, ShortlistCreate(name="Shared quota test")
        )
        rejected = await api_client.post(
            f"/api/v1/volunteer-shortlists/{shortlist.id}/interpret",
            json={
                "request": "Find volunteers with first aid",
                "request_id": str(uuid.uuid4()),
            },
        )
        assert rejected.status_code == 429, rejected.text
        assert rejected.json()["detail"]["code"] == "vimo_daily_quota"
        await db_session.rollback()
    source = await api_client.post(
        f"{root}/upshift-month/session-evidence",
        params=month,
        json={"events": [event_id]},
    )
    assert source.status_code == 200, source.text
    assert source.json()["data"] == {
        "sessions_present": 1,
        "sessions_expected": 2,
        "training_hours": "1.00",
    }
    uploaded_file = File(
        id=uuid.uuid4(),
        bucket="fixture-private",
        object_key=f"fixture/{uuid.uuid4()}.pdf",
        original_filename="school-report.pdf",
        mime_type="application/pdf",
        detected_mime_type="application/pdf",
        extension="pdf",
        size_bytes=32,
        visibility=FileVisibility.PRIVATE,
        status=FileStatus.READY,
        scan_status=ScanStatus.NOT_CONFIGURED,
        purpose="GENERAL_PRIVATE_DOCUMENT",
        uploaded_by_user_id=actor.user_id,
        is_temporary=True,
        expires_at=datetime.now(UTC) + timedelta(hours=1),
        verified_at=datetime.now(UTC),
    )
    db_session.add(uploaded_file)
    await db_session.flush()

    class ReportFileService:
        async def require_attachable_file(self, _actor, file_id, **_kwargs):
            assert file_id == uploaded_file.id
            return uploaded_file

        async def promote_file(self, _actor, file_id, **_kwargs):
            assert file_id == uploaded_file.id
            uploaded_file.is_temporary = False
            uploaded_file.expires_at = None
            return uploaded_file

    monkeypatch.setitem(
        app.dependency_overrides,
        get_file_service,
        lambda: ReportFileService(),
    )
    submit = await api_client.put(
        f"{root}/yvia-period",
        params=period,
        json={
            "version": 0,
            "action": "submit",
            "narrative": {
                "overview": "School update",
                "attachment_file_id": str(uploaded_file.id),
            },
        },
    )
    assert submit.status_code == 200, submit.text
    assert submit.json()["data"]["status"] == "DZONGKHAG_REVIEW"
    with_current = submit.json()["data"]["version"]
    first_report_id = submit.json()["data"]["report_id"]
    second_report = await api_client.put(
        f"{root}/yvia-period",
        params=period,
        json={"version": 0, "action": "save", "narrative": {}},
    )
    assert second_report.status_code == 200, second_report.text
    second_report_id = second_report.json()["data"]["report_id"]
    assert second_report_id != first_report_id
    own_reports = await api_client.get(f"{root}/yvia-period/list")
    assert own_reports.status_code == 200, own_reports.text
    assert len(own_reports.json()["data"]) == 2
    assert next(
        item["can_delete"]
        for item in own_reports.json()["data"]
        if item["report_id"] == second_report_id
    )
    deleted = await api_client.delete(
        f"{root}/yvia-period",
        params={**period, "report_id": second_report_id},
    )
    assert deleted.status_code == 200, deleted.text
    own_reports = await api_client.get(f"{root}/yvia-period/list")
    assert len(own_reports.json()["data"]) == 1

    rural = await api_client.put(
        f"{root}/upshift-month",
        params=month,
        json={
            "focal_person": "Fixture coordinator",
            "linked_events": [event_id],
            "monthly_engaged": {"male": 3, "female": 4},
            "training_hours": "2.50",
        },
    )
    assert rural.status_code == 200, rural.text
    for ext in ("docx", "pptx"):
        file = await api_client.get(f"{root}/upshift-month/export.{ext}", params=month)
        assert file.status_code == 200, file.text
        assert file.content.startswith(b"PK")
    no_plan = await api_client.get(f"{root}/annual-work-plan/2026")
    assert no_plan.status_code == 403

    actor = reviewer
    queue = await api_client.get(f"{root}/yvia-period/list")
    assert queue.status_code == 200, queue.text
    assert queue.json()["data"][0]["status"] == "DZONGKHAG_REVIEW"
    forwarded = await api_client.put(
        f"{root}/yvia-period",
        params={**period, "report_id": first_report_id},
        json={"version": with_current, "action": "forward"},
    )
    assert forwarded.status_code == 200, forwarded.text

    actor = final_reviewer
    approved = await api_client.put(
        f"{root}/yvia-period",
        params={**period, "report_id": first_report_id},
        json={"version": forwarded.json()["data"]["version"], "action": "approve"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["data"]["evidence"] == evidence
    exported = await api_client.get(
        f"{root}/yvia-period/export.docx",
        params={**period, "report_id": first_report_id},
    )
    assert exported.status_code == 200, exported.text
    assert exported.content.startswith(b"PK")
    plan = await api_client.put(
        f"{root}/annual-work-plan/2026",
        json={
            "goal": "Deliver community sessions",
            "actions": [
                {
                    "name": "School activities",
                    "responsible": "Fixture team",
                    "start_month": 1,
                    "due_on": "2026-01-30",
                    "completed_on": "2026-01-05",
                    "event_id": event_id,
                }
            ],
        },
    )
    assert plan.status_code == 200, plan.text
    assert plan.json()["data"]["statuses"] == ["Complete"]
    file = await api_client.get(f"{root}/annual-work-plan/2026/export.xlsx")
    assert file.status_code == 200, file.text
    assert file.content.startswith(b"PK")

    exports = await db_session.scalars(
        select(AuditOutbox.payload).where(
            AuditOutbox.payload["action"].astext == "REPORT_EXPORT_ISSUED"
        )
    )
    assert sorted(
        (row["entity_type"], row["changes"]["format"]) for row in exports
    ) == [
        ("annual_work_plan", "xlsx"),
        ("upshift_monthly_report", "docx"),
        ("upshift_monthly_report", "pptx"),
        ("yvia_period_report", "docx"),
    ]
    context = ReportContext.model_validate(period)
    totals = await read_reporting_evidence(
        db_session,
        reporting,
        ReportQuestion(
            dataset="activity",
            include_records=True,
            check_unusual=True,
            compare_with={"date_from": "2025-12-01", "date_to": "2025-12-31"},
        ),
        context,
    )
    assert totals["totals"]["registrations"] == 2
    assert totals["activity_access"] == "assigned_organizations"
    assigned_scope = await read_reporting_evidence(
        db_session,
        reporting,
        ReportQuestion(
            dataset="activity", window=context, organization="my assigned school"
        ),
        None,
    )
    assert assigned_scope["totals"] == totals["totals"]
    assert totals["totals"]["verified_attendance"] == 1
    assert totals["totals"]["pending_attendance"] == 1
    assert totals["event_performance_sample"][0]["present"] == 1
    assert totals["event_performance_sample"][0]["pending_review"] == 1
    assert totals["comparison"]["change"]["unique_participants"] == 1
    assert totals["baseline"]["periods"] == 0
    assert totals["completed_activity_records"][0]["source"]["href"].endswith(
        f"{event_id}?tab=report"
    )
    yvia = await read_reporting_evidence(
        db_session,
        reporting,
        ReportQuestion(
            dataset="yvia",
            window=context,
            organization=school_name,
        ),
        None,
    )
    assert yvia["records"][0]["activities_in_submitted_evidence"] == 1
    assert yvia["records"][0]["status"] == "APPROVED"
    assert "/reports/mine?" in yvia["records"][0]["source"]["href"]
    upshift = await read_reporting_evidence(
        db_session,
        reporting,
        ReportQuestion(
            dataset="upshift",
            window=context,
            organization=school_name,
            include_records=True,
        ),
        None,
    )
    row = upshift["records"][0]
    assert row["monthly_engaged"] == 7
    assert row["linked_session_evidence"]["sessions_present"] == 1
    assert row["differences_from_linked_sessions"] == ["training_hours"]
    assert "Fixture coordinator" not in json.dumps(row, default=str)
    with pytest.raises(HTTPException, match="Only an Administrator"):
        await read_reporting_evidence(
            db_session, reporting, ReportQuestion(dataset="work_plan", year=2026), None
        )
    admin_access = ReportAccess(final_reviewer, report_scope(final_reviewer))
    work_plan = await read_reporting_evidence(
        db_session, admin_access, ReportQuestion(dataset="work_plan", year=2026), None
    )
    assert work_plan["status_counts"] == {"Complete": 1}
    assert work_plan["actions"][0]["has_linked_activity"]
    assert not work_plan["actions"][0]["has_approved_activity_report"]

    digest = await reporting.digest(db_session)
    assert ReplayAccess(False, set(), {}, report_scope=digest).allows(
        {"report_scope": digest}
    )
    assignment = await db_session.scalar(
        select(OrganizationCoordinatorAssignment).where(
            OrganizationCoordinatorAssignment.user_id == reporting.actor.user_id,
            OrganizationCoordinatorAssignment.organization_id
            == context.organization_id,
        )
    )
    assert assignment is not None
    assignment.ended_at = datetime.now(UTC) - timedelta(days=1)
    await db_session.flush()
    new_digest = await reporting.digest(db_session)
    assert not ReplayAccess(False, set(), {}, report_scope=new_digest).allows(
        {"report_scope": digest}
    )
    revoked = await read_reporting_evidence(
        db_session, reporting, ReportQuestion(dataset="activity", window=context), None
    )
    assert revoked["totals"]["total_events"] == 0

    # An assignment outside the district cannot expand the caller's active role.
    outside_event = Event(
        title="Activity at separately assigned school",
        created_by_user_id=reviewer.user_id,
        event_type_id=event_type_id,
        status="COMPLETED",
        start_at=event_time,
        end_at=event_time + timedelta(hours=1),
    )
    db_session.add(outside_event)
    await db_session.flush()
    db_session.add_all(
        [
            EventDzongkhag(event_id=uuid.UUID(event_id), dzongkhag_id=district_id),
            EventOrganization(
                event_id=outside_event.id, organization_id=uuid.UUID(outside_id)
            ),
            OrganizationCoordinatorAssignment(
                user_id=reviewer.user_id,
                organization_id=uuid.UUID(outside_id),
                started_at=before,
            ),
        ]
    )
    await db_session.flush()
    app.dependency_overrides[get_actor] = lambda: reviewer
    response = await api_client.get(
        f"{programme}/analytics",
        params={
            "date_from": period["date_from"],
            "date_to": period["date_to"],
        },
    )
    assert response.status_code == 200, response.text
    assert {row["id"] for row in response.json()["data"]["events"]} == {event_id}
