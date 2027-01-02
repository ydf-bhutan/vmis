import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.audit.services.capture import capture
from app.modules.events.models import Event, EventRegistration
from app.modules.events.schemas import EventDraftInput
from app.modules.events.services.scheduling import check_coordinators

APPROVAL_REQUIRED_EVENT_FIELDS = (
    "title",
    "event_type_id",
    "start_at",
    "end_at",
    "sessions",
    "registration_closes_at",
    "timezone_name",
    "participation_format",
    "venue_name",
    "meeting_platform",
    "meeting_platform_name",
    "meeting_link",
    "capacity",
    "min_age",
    "max_age",
    "allowed_gender",
    "allowance_provided",
    "allowance_amount",
    "allowance_payment_basis",
    "visibility_scope",
    "audience_user_ids",
    "organization_ids",
    "dzongkhag_ids",
    "feedback_questions",
)


EVENT_CHANGE_FIELD_LABELS = {
    "service_hours": "Credited service hours",
    "title": "Event name",
    "event_type_id": "Event type",
    "start_at": "Start date and time",
    "end_at": "End date and time",
    "sessions": "Daily schedule",
    "registration_closes_at": "Registration deadline",
    "timezone_name": "Time zone",
    "participation_format": "Participation format",
    "venue_name": "Location",
    "meeting_platform": "Meeting platform",
    "meeting_platform_name": "Other meeting platform",
    "meeting_link": "Meeting link",
    "capacity": "Volunteer capacity",
    "min_age": "Minimum age",
    "max_age": "Maximum age",
    "allowed_gender": "Gender eligibility",
    "allowance_provided": "Volunteer allowance",
    "allowance_amount": "Allowance amount",
    "allowance_payment_basis": "Allowance basis",
    "visibility_scope": "Event audience",
    "audience_user_ids": "Individual audience",
    "organization_ids": "Organization / Institution audience",
    "dzongkhag_ids": "Dzongkhag audience",
    "feedback_questions": "Feedback questionnaire",
}


def event_change_current_values(event: Event) -> dict:
    return {
        "title": event.title,
        "event_type_id": event.event_type_id,
        "start_at": event.start_at,
        "end_at": event.end_at,
        "sessions": [
            {
                "start_at": session.start_at,
                "end_at": session.end_at,
                "service_hours": session.service_hours,
            }
            for session in event.sessions
        ],
        "registration_closes_at": event.registration_closes_at,
        "timezone_name": event.timezone_name,
        "participation_format": event.participation_format,
        "venue_name": event.venue_name or event.address,
        "meeting_platform": event.meeting_platform,
        "meeting_platform_name": event.meeting_platform_name,
        "meeting_link": event.meeting_link,
        "capacity": event.capacity,
        "min_age": event.min_age,
        "max_age": event.max_age,
        "allowed_gender": event.allowed_gender,
        "allowance_provided": event.allowance_provided,
        "allowance_amount": event.allowance_amount,
        "allowance_payment_basis": event.allowance_payment_basis,
        "visibility_scope": event.visibility_scope,
        "audience_user_ids": [link.user_id for link in event.audience_user_links],
        "organization_ids": [link.organization_id for link in event.organization_links],
        "dzongkhag_ids": [link.dzongkhag_id for link in event.dzongkhag_links],
        "feedback_questions": event.feedback_questions or [],
        "service_hours": event.service_hours,
    }


def audit_event_values(event: Event) -> dict:
    values = event_change_current_values(event)
    values.update(
        description=event.description,
        banner_file_id=event.banner_file_id,
        banner_theme=event.banner_theme,
        skill_ids={link.skill_id for link in event.skill_links},
        sdg_ids={link.sdg_id for link in event.sdg_links},
        focus_area_ids={link.focus_area_id for link in event.focus_area_links},
        gnh_pillar_ids={link.gnh_pillar_id for link in event.gnh_pillar_links},
        attachment_file_ids={link.file_id for link in event.file_links},
    )
    for field in ("audience_user_ids", "organization_ids", "dzongkhag_ids"):
        values[field] = set(values[field])
    return values


async def audit_event_edit(
    db: AsyncSession, event: Event, actor_id: uuid.UUID, before: dict
) -> None:
    after = audit_event_values(event)
    fields = sorted(key for key in before if before[key] != after[key])
    if not fields:
        return

    def schedule(values: dict) -> dict:
        return {
            **{
                key: values[key].isoformat() if values[key] else None
                for key in ("start_at", "end_at", "registration_closes_at")
                if key in fields
            },
            "session_count": len(values["sessions"]),
        }

    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_UPDATED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={
            "changed_fields": fields,
            "before": schedule(before),
            "after": schedule(after),
        },
    )


def same_event_field(field: str, current, proposed) -> bool:
    if field in {"organization_ids", "dzongkhag_ids", "audience_user_ids"}:
        return {str(value) for value in current} == {str(value) for value in proposed}
    if field == "feedback_questions":
        proposed_values = [item.model_dump(mode="json") for item in proposed]
        return proposed_values == current
    if field == "sessions":
        proposed_values = [
            {
                "start_at": item.start_at,
                "end_at": item.end_at,
                "service_hours": item.service_hours,
            }
            for item in proposed
        ]
        return proposed_values == current
    if field == "venue_name":
        return sanitize_html(current or "") == sanitize_html(proposed or "")
    return current == proposed


def changed_approval_fields(event: Event, data: EventDraftInput) -> list[str]:
    current_values = event_change_current_values(event)
    changed = [
        field
        for field in APPROVAL_REQUIRED_EVENT_FIELDS
        if not same_event_field(field, current_values[field], getattr(data, field))
    ]
    schedule_changed = any(
        field in changed
        for field in ("start_at", "end_at", "timezone_name", "sessions")
    )
    if schedule_changed and data.service_hours != event.service_hours:
        changed.append("service_hours")
    return changed


async def validate_published_edit(
    db: AsyncSession,
    event: Event,
    data: EventDraftInput,
    now: datetime,
    actor_id: uuid.UUID,
) -> None:
    if data.start_at is None or data.start_at <= now:
        raise HTTPException(409, "Set a future start time for the published event")
    registered_count = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event.id,
            EventRegistration.status == "REGISTERED",
        )
    )
    if not registered_count:
        current = event_change_current_values(event)
        if any(
            not same_event_field(field, current[field], getattr(data, field))
            for field in ("start_at", "end_at", "sessions", "timezone_name")
        ):
            await check_coordinators(db, event, actor_id, data)
        return
    if data.capacity is not None and data.capacity < registered_count:
        raise HTTPException(
            409, f"Capacity must cover all {registered_count} registered volunteers"
        )
    locked_fields = (
        "start_at",
        "end_at",
        "sessions",
        "timezone_name",
        "participation_format",
        "venue_name",
        "meeting_platform",
        "meeting_platform_name",
        "meeting_link",
        "min_age",
        "max_age",
        "allowed_gender",
        "allowance_provided",
        "allowance_amount",
        "allowance_payment_basis",
        "visibility_scope",
        "audience_user_ids",
        "organization_ids",
        "dzongkhag_ids",
        "service_hours",
    )
    current = event_change_current_values(event)
    locked_changes = [
        EVENT_CHANGE_FIELD_LABELS[field]
        for field in locked_fields
        if not same_event_field(field, current[field], getattr(data, field))
    ]
    if locked_changes:
        raise HTTPException(
            409,
            "These fields are locked because volunteers are registered: "
            + ", ".join(locked_changes),
        )
