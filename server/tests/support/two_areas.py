"""Two separate areas with one record of every kind, for permission checks.

Every name, title and text starts with the area's marker, so a response that contains
the other area's marker has revealed something.
"""

import io
import re
import uuid
import zipfile
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import select

from app.modules.announcements.models import Announcement, AnnouncementOrganization
from app.modules.assistant.models import (
    AssistantConversation,
    AssistantConversationTurn,
)
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    CoordinatorApplication,
    CoordinatorApplicationDraft,
    OrganizationCoordinatorAssignment,
)
from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventCertificateRequest,
    EventDzongkhag,
    EventFeedback,
    EventFile,
    EventOrganization,
    EventRegistration,
    EventReport,
    EventSession,
)
from app.modules.feedback.models import FeedbackFormVersion, FeedbackSubmission
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.locations.models import Location, LocationType
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRegistrationRequest,
    OrganizationType,
)
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.reports.models import ConsolidatedReport, ProgrammeReport
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.modules.skills.models.skill import Skill
from app.modules.testimonials.models import Testimonial
from app.modules.volunteer_shortlists.models import VolunteerShortlist
from app.modules.volunteers.models import VolunteerApplication, VolunteerConsent

NOW = datetime.now(UTC).replace(microsecond=0)
DAY = timedelta(days=1)


class Area(SimpleNamespace):
    """One Dzongkhag, its Organization / Institution, its people and records."""


async def build_area(access, marker: str, position: int) -> Area:
    db = access.session

    async def add(row):
        db.add(row)
        await db.flush()
        return row

    def text(name):
        return f"{marker} {name}"

    async def person(label, role=None):
        user = await access.user(role=role or await access.system_role("USER"))
        user.profile.first_name = text(label)
        user.profile.location_id = area.dzongkhag
        await db.flush()
        return user

    async def file(owner, purpose="GENERAL_PRIVATE_DOCUMENT"):
        return await add(
            File(
                bucket="test",
                object_key=uuid.uuid4().hex,
                original_filename=text(f"{purpose.lower()}.pdf"),
                mime_type="application/pdf",
                detected_mime_type="application/pdf",
                size_bytes=128,
                status=FileStatus.READY,
                verified_at=NOW,
                is_temporary=False,
                purpose=purpose,
                uploaded_by_user_id=owner.id,
            )
        )

    async def event(name, **values):
        row = await add(
            Event(
                title=text(f"event {name}"),
                description=text("event details"),
                event_type_id=event_type.id,
                created_by_user_id=area.cluster.id,
                capacity=20,
                service_hours=Decimal(2),
                venue_name=text("venue"),
                **values,
            )
        )
        db.add_all(
            [
                EventOrganization(event_id=row.id, organization_id=area.org.id),
                EventDzongkhag(event_id=row.id, dzongkhag_id=area.dzongkhag),
            ]
        )
        await db.flush()
        return row

    area = Area(marker=marker)
    area.dzongkhag = await db.scalar(
        select(Location.id)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .where(LocationType.code == "DZONGKHAG", Location.is_active.is_(True))
        .order_by(Location.name)
        .offset(position)
        .limit(1)
    )
    assert area.dzongkhag, "Seed geography in the disposable database first"
    kind = await db.scalar(select(OrganizationType).limit(1)) or await add(
        OrganizationType(code=f"T{uuid.uuid4().hex[:12].upper()}", name="School")
    )
    area.org_type = kind.id
    area.org = await add(
        Organization(
            name=text("organization"),
            organization_type_id=kind.id,
            status="ACTIVE",
            location_id=area.dzongkhag,
        )
    )

    area.cluster = await person(
        "cluster coordinator", await access.system_role("CLUSTER_COORDINATOR")
    )
    area.dzongkhag_coordinator = await person(
        "dzongkhag coordinator", await access.system_role("DZONGKHAG_COORDINATOR")
    )
    area.org_assignment = await add(
        OrganizationCoordinatorAssignment(
            user_id=area.cluster.id,
            organization_id=area.org.id,
            started_at=NOW - DAY,
            source="ADMIN_MANUAL",
        )
    )
    area.area_assignment = await add(
        AdministrativeAreaCoordinatorAssignment(
            user_id=area.dzongkhag_coordinator.id,
            administrative_area_id=area.dzongkhag,
            started_at=NOW - DAY,
            is_active=True,
        )
    )
    area.volunteer = await person("volunteer", await access.system_role("VOLUNTEER"))
    area.volunteer.volunteer_enrolled_at = NOW - DAY
    area.applicant = await person("applicant")

    area.active_membership = await add(
        OrganizationMembership(
            user_id=area.volunteer.id,
            organization_id=area.org.id,
            status="ACTIVE",
            is_primary=True,
        )
    )
    area.membership = await add(
        OrganizationMembership(
            user_id=area.applicant.id,
            organization_id=area.org.id,
            status="PENDING",
            application_message_html=text("membership message"),
        )
    )
    area.volunteer_application = await add(
        VolunteerApplication(user_id=area.applicant.id, status="PENDING")
    )
    area.consent = await add(
        VolunteerConsent(
            volunteer_user_id=area.applicant.id,
            organization_id=area.org.id,
            guardian_name=text("guardian"),
            guardian_relationship="Parent",
            guardian_phone="+97517123456",
            document_file_id=(await file(area.applicant, "CONSENT_DOCUMENT")).id,
            status="PENDING",
        )
    )
    skill = await db.scalar(select(Skill).limit(1)) or await add(
        Skill(name=f"Skill {uuid.uuid4().hex}")
    )
    area.portfolio = await add(
        PortfolioRecord(
            user_id=area.volunteer.id,
            request_id=uuid.uuid4(),
            kind="SKILL",
            skill_id=skill.id,
            title=text("skill"),
            verification_required=True,
            review_destination="COORDINATOR",
            policy_version=1,
            status="PENDING",
            document_file_id=(await file(area.volunteer, "PORTFOLIO_EVIDENCE")).id,
        )
    )
    area.org_request = await add(
        OrganizationRegistrationRequest(
            applicant_user_id=area.applicant.id,
            organization_name=text("requested organization"),
            organization_type_id=kind.id,
            location_id=area.dzongkhag,
            status="PENDING",
        )
    )
    area.application = await add(
        CoordinatorApplication(
            applicant_user_id=area.applicant.id,
            organization_id=area.org.id,
            organization_affiliation_confirmed=True,
            application_type="ORGANIZATION",
            status="PENDING",
            reason=text("application reason"),
            supporting_file_id=(
                await file(area.applicant, "COORDINATOR_SUPPORTING_DOCUMENT")
            ).id,
        )
    )
    area.draft = await add(
        CoordinatorApplicationDraft(
            applicant_user_id=area.applicant.id, kind="dzongkhag"
        )
    )

    event_type = await db.scalar(select(EventType).limit(1)) or await add(
        EventType(name=f"Type {uuid.uuid4().hex}")
    )
    area.event_type = event_type.id
    ahead = {"start_at": NOW + 5 * DAY, "end_at": NOW + 6 * DAY}
    area.event_draft = await event("draft", **ahead)
    area.event_pending = await event(
        "pending", status="PENDING_APPROVAL", approval_status="PENDING", **ahead
    )
    area.event_open = await event(
        "open",
        status="OPEN",
        approval_status="APPROVED",
        published_at=NOW - DAY,
        registration_closes_at=NOW + 4 * DAY,
        **ahead,
    )
    area.event_members = await event(
        "members only",
        status="OPEN",
        approval_status="APPROVED",
        visibility_scope="RESTRICTED",
        published_at=NOW - DAY,
        registration_closes_at=NOW + 4 * DAY,
        **ahead,
    )
    area.event_done = await event(
        "done",
        status="COMPLETED",
        approval_status="APPROVED",
        published_at=NOW - 9 * DAY,
        completed_at=NOW - 2 * DAY,
        start_at=NOW - 4 * DAY,
        end_at=NOW - 3 * DAY,
    )
    done = area.event_done
    area.open_registration = await add(
        EventRegistration(
            event_id=area.event_open.id, volunteer_user_id=area.volunteer.id
        )
    )
    area.registration = await add(
        EventRegistration(
            event_id=done.id,
            volunteer_user_id=area.volunteer.id,
            attendance_status="PRESENT",
        )
    )
    area.session = await add(
        EventSession(
            event_id=done.id,
            session_order=0,
            session_date=(NOW - 4 * DAY).date(),
            start_at=NOW - 4 * DAY,
            end_at=NOW - 3 * DAY,
            service_hours=Decimal(2),
        )
    )
    area.event_file = await file(area.cluster, "EVENT_ATTACHMENT")
    await add(
        EventFile(
            event_id=area.event_draft.id,
            file_id=area.event_file.id,
            uploaded_by_user_id=area.cluster.id,
        )
    )
    area.hours = await add(
        ServiceHourRecord(
            registration_id=area.registration.id,
            event_id=done.id,
            volunteer_user_id=area.volunteer.id,
            hours=Decimal(2),
            source="CHECK_IN_OUT",
            status="PENDING",
        )
    )
    area.event_feedback = await add(
        EventFeedback(
            event_id=done.id,
            volunteer_user_id=area.volunteer.id,
            overall_rating=4,
            content=text("event feedback"),
        )
    )
    area.event_report = await add(
        EventReport(
            event_id=done.id,
            submitted_by_user_id=area.cluster.id,
            event_summary=text("report summary"),
            results_challenges=text("report challenges"),
            status="SUBMITTED",
            workflow_stage="DZONGKHAG_REVIEW",
            submitted_at=NOW - DAY,
        )
    )
    area.certificate_request = await add(
        EventCertificateRequest(
            event_id=done.id,
            requested_by_user_id=area.cluster.id,
            requested_at=NOW - DAY,
            rationale=text("certificate rationale"),
            requested_recipient_count=1,
        )
    )
    await add(CoordinatorServiceContribution(event_id=done.id, user_id=area.cluster.id))

    month = {"date_from": date(2026, 1, 1), "date_to": date(2026, 1, 31)}
    area.programme_report = await add(
        ProgrammeReport(
            kind="YVIA_PROGRESS",
            title=text("programme report"),
            organization_id=area.org.id,
            dzongkhag_id=area.dzongkhag,
            submitted_by_user_id=area.cluster.id,
            file_id=(await file(area.cluster, "PROGRAMME_REPORT_PDF")).id,
            status="WITH_DZONGKHAG",
            **month,
        )
    )
    area.consolidated = await add(
        ConsolidatedReport(
            dzongkhag_id=area.dzongkhag,
            submitted_by_user_id=area.dzongkhag_coordinator.id,
            title=text("consolidated report"),
            status="SUBMITTED",
            submitted_at=NOW - DAY,
            **month,
        )
    )

    area.private_file = await file(area.volunteer)
    area.testimonial = await add(
        Testimonial(
            submitter_user_id=area.volunteer.id,
            title=text("testimonial"),
            experience_description=text("experience"),
            lessons_learned=text("lessons"),
        )
    )
    form = await db.scalar(select(FeedbackFormVersion).limit(1)) or await add(
        FeedbackFormVersion(version=9001, status="ARCHIVED")
    )
    area.feedback = await add(
        FeedbackSubmission(
            user_id=area.volunteer.id,
            form_version_id=form.id,
            role_code="VOLUNTEER",
            request_id=uuid.uuid4(),
        )
    )
    message = await add(
        NotificationMessage(
            idempotency_key=uuid.uuid4().hex,
            fingerprint=uuid.uuid4().hex,
            type="TEST",
            category="SYSTEM",
            title=text("notification"),
            body=text("notification body"),
            channels=["IN_APP"],
        )
    )
    area.notification = await add(
        NotificationReceipt(message_id=message.id, user_id=area.volunteer.id)
    )
    area.conversation = await add(
        AssistantConversation(
            id=uuid.uuid4(),
            owner_id=area.volunteer.id,
            title=text("conversation"),
            updated_at=NOW,
        )
    )
    await add(
        AssistantConversationTurn(
            id=uuid.uuid4(),
            conversation_id=area.conversation.id,
            position=0,
            prompt=text("question"),
        )
    )
    area.shortlist = await add(
        VolunteerShortlist(owner_user_id=area.cluster.id, name=text("shortlist"))
    )
    area.announcement = await add(
        Announcement(
            title=text("announcement"),
            content=text("announcement details"),
            status="PUBLISHED",
            publish_method="NOW",
            published_at=NOW - DAY,
            target_all=False,
        )
    )
    await add(
        AnnouncementOrganization(
            announcement_id=area.announcement.id, organization_id=area.org.id
        )
    )
    area.announcement_draft = await add(
        Announcement(title=text("draft announcement"), content=text("draft details"))
    )
    await db.commit()
    return area


# The first matching prefix supplies the records for the path's own ID.
RECORDS = (
    ("/events/certificate-requests/{request_id}", lambda a: [a.certificate_request]),
    (
        "/events/{event_id}",
        lambda a: [
            a.event_draft,
            a.event_pending,
            a.event_open,
            a.event_members,
            a.event_done,
        ],
    ),
    ("/me/service-hours/contributions/{event_id}", lambda a: [a.event_done]),
    ("/admin/organizations/{organization_id}", lambda a: [a.org]),
    ("/admin/organization-registration-requests/", lambda a: [a.org_request]),
    ("/organization-registration-requests/", lambda a: [a.org_request]),
    ("/me/organization-registration-requests/", lambda a: [a.org_request]),
    ("/admin/coordinator-applications/", lambda a: [a.application]),
    ("/coordinator-applications/", lambda a: [a.application]),
    ("/me/coordinator-applications/", lambda a: [a.application]),
    ("/me/coordinator-application-drafts/{draft_id}", lambda a: [a.draft]),
    (
        "/admin/coordinators/{user_id}",
        lambda a: [a.cluster, a.dzongkhag_coordinator],
    ),
    ("/admin/public-coordinators/{user_id}", lambda a: [a.cluster]),
    ("/admin/organization-coordinator-assignments/", lambda a: [a.org_assignment]),
    (
        "/admin/administrative-area-coordinator-assignments/",
        lambda a: [a.area_assignment],
    ),
    ("/admin/reports/consolidated/{report_id}", lambda a: [a.consolidated]),
    ("/admin/reports/{report_id}/transition", lambda a: [a.event_report]),
    ("/programme-reports/{report_id}", lambda a: [a.programme_report]),
    ("/admin/volunteer-applications/", lambda a: [a.volunteer_application]),
    ("/admin/volunteer-consents/", lambda a: [a.consent]),
    ("/coordinator/volunteer-consents/", lambda a: [a.consent]),
    ("/coordinator/organization-memberships/", lambda a: [a.membership]),
    ("/me/organization-memberships/", lambda a: [a.active_membership]),
    ("/admin/users/{user_id}/portfolio", lambda a: [a.volunteer]),
    ("/admin/volunteers/{user_id}", lambda a: [a.volunteer]),
    ("/coordinator/volunteers/{user_id}", lambda a: [a.volunteer]),
    ("/users/{user_id}", lambda a: [a.volunteer, a.applicant, a.cluster]),
    ("/portfolio-records/", lambda a: [a.portfolio]),
    ("/me/portfolio-records/", lambda a: [a.portfolio]),
    ("/volunteer-shortlists/", lambda a: [a.shortlist]),
    ("/files/{file_id}", lambda a: [a.private_file, a.event_file]),
    ("/testimonials/", lambda a: [a.testimonial]),
    ("/admin/testimonials/", lambda a: [a.testimonial]),
    ("/feedback/submissions/me/", lambda a: [a.feedback]),
    ("/admin/feedback/submissions/", lambda a: [a.feedback]),
    ("/me/notifications/", lambda a: [a.notification]),
    ("/assistant/conversations/", lambda a: [a.conversation]),
    ("/announcements/", lambda a: [a.announcement, a.announcement_draft]),
)


def record_paths(path: str, area: Area) -> list[tuple[str, str]]:
    """(record label, concrete path) for each of the area's records on this route."""
    short = path.removeprefix("/api/v1")
    records = next((get for prefix, get in RECORDS if short.startswith(prefix)), None)
    if records is None:
        return []
    others = {
        "registration_id": area.registration.id,
        "session_id": area.session.id,
        "feedback_id": area.event_feedback.id,
        "file_id": area.event_file.id,
        "user_id": area.cluster.id,
        "kind": "organization",
    }
    result = []
    for record in records(area):
        first = iter([record.id])

        def value(match, first=first):
            identifier = next(first, None)
            if identifier is not None:
                return str(identifier)
            if match[1] == "action":
                if "psea" in short:
                    return "approve"
                return "add" if "/volunteers/" in short else "archive"
            return str(others.get(match[1], uuid.uuid4()))

        label = next(name for name, item in vars(area).items() if item is record)
        result.append((label, re.sub(r"\{([^}]+)\}", value, path)))
    return result


def example(schema: dict, components: dict, name: str = ""):
    """A plausible value for one JSON schema, so a refusal is not a validation error."""
    if "$ref" in schema:
        return example(components[schema["$ref"].rsplit("/", 1)[1]], components, name)
    for key in ("anyOf", "oneOf", "allOf"):
        if key in schema:
            options = [item for item in schema[key] if item.get("type") != "null"]
            return example(options[0], components, name)
    if "const" in schema:
        return schema["const"]
    if "enum" in schema:
        return schema["enum"][0]
    kind = schema.get("type")
    if kind == "object" or "properties" in schema:
        needed = schema.get("required", [])
        return {
            key: example(value, components, key)
            for key, value in schema.get("properties", {}).items()
            if key in needed
        }
    if kind == "array":
        count = schema.get("minItems", 0)
        return [example(schema["items"], components, name) for _ in range(count)]
    if kind in {"integer", "number"}:
        return max(1, schema.get("minimum", 1))
    if kind == "boolean":
        return True
    if name in {"decision", "status"}:
        return "APPROVED"
    pattern = schema.get("pattern") or ""
    if "a-f0-9" in pattern:
        return "a" * 64
    return {
        "uuid": str(uuid.uuid4()),
        "date": "2026-02-01",
        "date-time": (NOW + DAY).isoformat(),
        "email": "someone@example.com",
    }.get(schema.get("format"), "Permission check text")


# Values the schema cannot express, so the request reaches the access check.
COMPLETE = {
    "/events/{event_id}/report": {
        "event_summary": "Permission check summary",
        "results_challenges": "Permission check results",
    },
    "/portfolio-records/{identifier}/resubmit": {"skill_id": str(uuid.uuid4())},
    "/selection/apply": {"preview_digest": "a" * 64},
    "/contributions/{event_id}": {
        "intervals": [
            {
                "start": (NOW - 4 * DAY).isoformat(),
                "end": (NOW - 4 * DAY + timedelta(hours=1)).isoformat(),
            }
        ]
    },
}


def request_arguments(spec: dict, method: str, path: str, area: Area) -> dict:
    operation = spec["paths"][path][method.lower()]
    components = spec["components"]["schemas"]
    params = {
        item["name"]: example(item["schema"], components, item["name"])
        for item in operation.get("parameters", [])
        if item["in"] == "query" and item.get("required")
    }
    arguments: dict = {"params": params} if params else {}
    content = operation.get("requestBody", {}).get("content", {})
    if "multipart/form-data" in content:
        arguments["files"] = {
            "file": (
                "rows.csv",
                f"Registration ID,Attendance status\n{area.registration.id},PRESENT\n",
                "text/csv",
            )
        }
    elif "application/json" in content:
        body = example(content["application/json"]["schema"], components)
        if isinstance(body, dict):
            known = {
                "dzongkhag_id": str(area.dzongkhag),
                "event_type_id": str(area.event_type),
                "registration_ids": [str(area.registration.id)],
                "volunteer_ids": [str(area.volunteer.id)],
                "date_from": "2026-01-01",
            }
            body |= {key: value for key, value in known.items() if key in body}
            body |= next(
                (extra for end, extra in COMPLETE.items() if path.endswith(end)), {}
            )
        arguments["json"] = body
    return arguments


def revealed(response, area: Area) -> set[str]:
    """The area's records whose text appears in a response, workbook or document."""
    content = response.content
    if content[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            content = b" ".join(archive.read(name) for name in archive.namelist())
    found = re.findall(rf"{area.marker} ([a-z_ ]+)", content.decode("utf8", "ignore"))
    return {name.strip() for name in found}
