import re
import uuid
from datetime import UTC, datetime
from html import unescape
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import Event, EventApprovalAction
from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories.events import get_event
from app.modules.events.schemas import (
    EventChangeFieldRead,
    EventChangeRequestRead,
    EventChangeReviewInput,
    EventDraftInput,
    EventRead,
)
from app.modules.events.services.event_access import (
    require_event_visible,
    require_other_reviewer,
)
from app.modules.events.services.event_draft_fields import apply_input
from app.modules.events.services.event_edit_notices import (
    notify_recipients,
    notify_volunteers_of_edit,
)
from app.modules.events.services.event_edits import (
    APPROVAL_REQUIRED_EVENT_FIELDS,
    EVENT_CHANGE_FIELD_LABELS,
    audit_event_edit,
    audit_event_values,
    changed_approval_fields,
    event_change_current_values,
    validate_published_edit,
)
from app.modules.events.services.event_policies import (
    apply_audience_policy,
    get_submission_policy,
)
from app.modules.events.services.event_publishing import validate_publish_ready
from app.modules.events.services.event_views import event_read
from app.modules.locations.models.location import Location
from app.modules.notifications.schemas.notification import (
    NotificationSend,
    subject_line,
)
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.organizations.models.organization import Organization
from app.modules.users.models import User


async def _change_field_value(
    db: AsyncSession, event: Event, data: EventDraftInput, field: str
) -> EventChangeFieldRead:
    current = event_change_current_values(event)
    proposed = {name: getattr(data, name) for name in APPROVAL_REQUIRED_EVENT_FIELDS}
    proposed["service_hours"] = data.service_hours
    current_value = current[field]
    proposed_value = proposed[field]

    async def display(value, *, proposed_value: bool = False) -> str:
        if value is None or value == "":
            return "Not set"
        if field == "event_type_id":
            if not proposed_value:
                return event.event_type.name
            name = await db.scalar(select(EventType.name).where(EventType.id == value))
            return name or "Unavailable event type"
        if field in {"start_at", "end_at", "registration_closes_at"}:
            return value.astimezone(ZoneInfo(event.timezone_name)).strftime(
                "%b %d, %Y %I:%M %p"
            )
        if field == "venue_name":
            return " ".join(unescape(re.sub(r"<[^>]*>", " ", str(value))).split())
        if field == "sessions":
            if not value:
                return "No separate daily sessions"
            timezone = ZoneInfo(
                data.timezone_name if proposed_value else event.timezone_name
            )
            details = []
            for index, session in enumerate(value[:8], start=1):
                if isinstance(session, dict):
                    start_at = session["start_at"]
                    end_at = session["end_at"]
                    hours = session["service_hours"]
                else:
                    start_at = session.start_at
                    end_at = session.end_at
                    hours = session.service_hours
                local_start = start_at.astimezone(timezone)
                local_end = end_at.astimezone(timezone)
                details.append(
                    f"Day {index}, {local_start:%b %d}: "
                    f"{local_start:%I:%M %p}–{local_end:%I:%M %p}, {hours} hours"
                )
            if len(value) > len(details):
                details.append(f"and {len(value) - len(details)} more days")
            return "; ".join(details)
        if field == "organization_ids":
            names = (
                [link.organization.name for link in event.organization_links]
                if not proposed_value
                else list(
                    await db.scalars(
                        select(Organization.name).where(Organization.id.in_(value))
                    )
                )
                if value
                else []
            )
            return ", ".join(names) or "None"
        if field == "dzongkhag_ids":
            names = (
                [link.dzongkhag.name for link in event.dzongkhag_links]
                if not proposed_value
                else list(
                    await db.scalars(
                        select(Location.name).where(Location.id.in_(value))
                    )
                )
                if value
                else []
            )
            return ", ".join(names) or "None"
        if field == "audience_user_ids":
            if not value:
                return "None"
            return (
                ", ".join(
                    await db.scalars(
                        select(User.username)
                        .where(User.id.in_(value))
                        .order_by(User.username)
                    )
                )
                or "Unavailable users"
            )
        if field == "feedback_questions":
            questions = (
                current_value
                if not proposed_value
                else [question.model_dump(mode="json") for question in value]
            )
            return "\n".join(question.get("prompt", "") for question in questions)
        if field == "allowed_gender":
            return str(value).replace("_", " ").title()
        if field == "participation_format":
            return str(value).replace("_", " ").title()
        if field == "visibility_scope":
            return "All volunteers" if value == "ALL_VOLUNTEERS" else "Restricted"
        if field == "allowance_provided":
            return "Yes" if value else "No"
        if field == "allowance_amount":
            return f"Nu. {value}"
        if field == "allowance_payment_basis":
            return str(value).replace("_", " ").title()
        if field in {"min_age", "max_age"}:
            return str(value)
        if field == "timezone_name":
            return str(value)
        return str(value)

    current_text = await display(current_value)
    proposed_text = await display(proposed_value, proposed_value=True)
    label = EVENT_CHANGE_FIELD_LABELS[field]
    if field in {"min_age", "max_age"}:
        current_text = (
            f"{current['min_age'] if current['min_age'] is not None else 'No minimum'} – "
            f"{current['max_age'] if current['max_age'] is not None else 'No maximum'}"
        )
        proposed_text = (
            f"{proposed['min_age'] if proposed['min_age'] is not None else 'No minimum'} – "
            f"{proposed['max_age'] if proposed['max_age'] is not None else 'No maximum'}"
        )
        label = "Volunteer age range"
    return EventChangeFieldRead(
        label=label,
        current_value=current_text,
        proposed_value=proposed_text,
    )


async def get_event_change_request(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventChangeRequestRead | None:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    await require_event_visible(
        db,
        event,
        actor_id,
        is_admin="events.manage_all" in permissions,
        can_review="events.approve" in permissions,
    )
    request = next(
        (
            item
            for item in event.approval_requests
            if item.request_type == "CHANGE" and item.status == "PENDING"
        ),
        None,
    )
    if request is None or request.proposed_data is None:
        return None
    proposal = EventDraftInput.model_validate(request.proposed_data)
    changed_fields = changed_approval_fields(event, proposal)
    fields: list[EventChangeFieldRead] = []
    seen: set[str] = set()
    for field in changed_fields:
        if field in {"min_age", "max_age"}:
            if "age_range" in seen:
                continue
            seen.add("age_range")
            field = "min_age"
        fields.append(await _change_field_value(db, event, proposal, field))
    return EventChangeRequestRead(
        request_id=request.id,
        event_id=event.id,
        submitted_by_user_id=request.submitted_by_user_id,
        submitted_at=request.submitted_at,
        fields=fields,
    )


async def review_event_change_request(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventChangeReviewInput,
    actor_id: uuid.UUID,
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    request = next(
        (
            item
            for item in event.approval_requests
            if item.id == data.request_id
            and item.request_type == "CHANGE"
            and item.status == "PENDING"
        ),
        None,
    )
    if request is None or request.proposed_data is None:
        raise HTTPException(404, "Pending event change request not found")
    await require_other_reviewer(
        db, actor_id, {event.created_by_user_id, request.submitted_by_user_id}
    )
    now = datetime.now(UTC)
    if data.decision == "REJECT" and len((data.comment or "").strip()) < 3:
        raise HTTPException(422, "Enter a review reason with at least 3 characters")
    if data.decision == "APPROVE":
        if event.approval_status != "APPROVED":
            raise HTTPException(
                409,
                "This event does not require approval for published changes",
            )
        if event.status != "OPEN" or event.start_at is None or event.start_at <= now:
            raise HTTPException(
                409,
                "This event change request can no longer be approved because the event has started",
            )
        proposal = apply_audience_policy(
            EventDraftInput.model_validate(request.proposed_data),
            await get_submission_policy(
                db,
                event.created_by_user_id
                if await access_repo.co_managed_event_ids(
                    db, request.submitted_by_user_id, [event.id]
                )
                else request.submitted_by_user_id,
            ),
        )
        await validate_published_edit(db, event, proposal, now, actor_id)
        before_edit = audit_event_values(event)
        try:
            await apply_input(
                db,
                event,
                proposal,
                actor_id,
                file_owner_id=request.submitted_by_user_id,
            )
            validate_publish_ready(event)
            await audit_event_edit(db, event, actor_id, before_edit)
        except HTTPException:
            await db.rollback()
            raise
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                409, "The proposed event changes could not be applied"
            ) from None
    action = "APPROVED" if data.decision == "APPROVE" else "REJECTED"
    request.status = action
    request.reviewed_by_user_id = actor_id
    request.comment = data.comment
    request.resolved_at = now
    db.add(
        EventApprovalAction(
            approval_request_id=request.id,
            actor_user_id=actor_id,
            action=action,
            comment=data.comment,
        )
    )
    await capture(
        db,
        actor_user_id=actor_id,
        action=f"EVENT_CHANGE_{action}",
        entity_type="event",
        entity_id=event.id,
        changes={"request_id": str(request.id), "from": "PENDING", "to": action},
    )
    await mark_review_handled(db, "event_change", request.id)
    if action == "APPROVED":
        await notify_volunteers_of_edit(db, event, actor_id, before_edit)
        if request.submitted_by_user_id != actor_id:
            await notify_recipients(
                db,
                NotificationSend(
                    type="EVENT_CHANGE_APPROVED",
                    category="EVENT",
                    title="Event changes approved",
                    body=f'YDF approved your proposed changes to "{event.title}". The event now shows them.',
                    recipient_ids=[request.submitted_by_user_id],
                    channels=["IN_APP"],
                    action_path=f"/dashboard/events/{event.id}",
                    idempotency_key=f"event-change-approved:{request.id}:proposer",
                ),
                [request.submitted_by_user_id],
            )
    elif request.submitted_by_user_id != actor_id:
        body = f'YDF did not approve your proposed changes to "{event.title}". Reviewer comment: {(data.comment or "").strip()}'
        await notify_recipients(
            db,
            NotificationSend(
                type="EVENT_CHANGE_REJECTED",
                category="EVENT",
                title="Event changes not approved",
                body=body,
                recipient_ids=[request.submitted_by_user_id],
                channels=["IN_APP", "EMAIL"],
                action_path=f"/dashboard/events/{event.id}",
                email_subject=subject_line(
                    f"Event changes not approved: {event.title}"
                ),
                email_body=body,
                idempotency_key=f"event-change-rejected:{request.id}",
            ),
            [request.submitted_by_user_id],
        )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)
