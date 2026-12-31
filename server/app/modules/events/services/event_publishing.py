import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import Event, EventApprovalAction, EventApprovalRequest
from app.modules.events.repositories.events import get_event
from app.modules.events.schemas import EventRead, EventReviewInput
from app.modules.events.schemas.session import EventScheduleCheck
from app.modules.events.services.event_access import (
    require_event_management_access,
    require_other_reviewer,
    require_owner_or_admin,
)
from app.modules.events.services.event_edit_notices import notify_recipients
from app.modules.events.services.event_lifecycle import protected_event_ids
from app.modules.events.services.event_policies import (
    get_submission_policy,
    set_publication_scope,
)
from app.modules.events.services.event_views import event_read
from app.modules.events.services.scheduling import check_coordinators, schedule_conflict
from app.modules.notifications.schemas.notification import (
    NotificationSend,
    subject_line,
)
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.onboarding.models import WorkflowEvent


async def preview_event_schedule(
    db: AsyncSession, data: EventScheduleCheck, actor_id: uuid.UUID
) -> None:
    if data.event_id is None:
        conflict = await schedule_conflict(
            db, None, data, actor_id, personal=True, preview=True
        )
        if conflict:
            raise HTTPException(409, conflict)
        return
    event = await get_event(db, data.event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    if (
        event.status == "OPEN"
        and (event.start_at, event.end_at) == (data.start_at, data.end_at)
        and [(s.start_at, s.end_at) for s in event.sessions]
        == [(s.start_at, s.end_at) for s in data.sessions]
    ):
        # An unrelated edit must not reapply a newly increased scheduling gap.
        return
    await check_coordinators(db, event, actor_id, data, preview=True)


def validate_publish_ready(event: Event) -> None:
    if not event.start_at or not event.end_at:
        raise HTTPException(422, "Add the event schedule before submitting")
    if not event.registration_closes_at:
        raise HTTPException(422, "Set a registration deadline before submitting")
    if event.registration_closes_at > event.start_at:
        raise HTTPException(
            422, "Registration deadline cannot be after the event starts"
        )
    if event.service_hours is None:
        raise HTTPException(422, "Set the credited service hours before submitting")
    if event.allowance_provided and (
        event.allowance_amount is None or event.allowance_payment_basis is None
    ):
        raise HTTPException(
            422, "Set the allowance amount and payment basis before submitting"
        )
    if event.visibility_scope == "RESTRICTED" and not (
        event.organization_links or event.dzongkhag_links or event.audience_user_links
    ):
        raise HTTPException(
            422, "Select at least one Organization / Institution, Dzongkhag, or user"
        )
    if event.participation_format in {"IN_PERSON", "HYBRID"} and not (
        event.venue_name or event.address
    ):
        raise HTTPException(422, "Add a venue or meeting point before submitting")
    if event.participation_format in {"VIRTUAL", "HYBRID"}:
        if not event.meeting_platform or not event.meeting_link:
            raise HTTPException(
                422, "Add a meeting platform and link before submitting"
            )
        if event.meeting_platform == "OTHER" and not event.meeting_platform_name:
            raise HTTPException(
                422, "Name the other meeting platform before submitting"
            )


# Publishing needs the start this far ahead, so volunteers can still see and
# register for a same-day event.
MINIMUM_START_LEAD = timedelta(minutes=30)


def _validate_publication_window(
    event: Event, now: datetime, *, lead: timedelta = timedelta(0)
) -> None:
    if event.start_at is None or event.start_at <= now:
        raise HTTPException(409, "Set a future start time before publishing")
    if event.start_at < now + lead:
        raise HTTPException(
            409,
            f"Set a start time at least {int(lead.total_seconds() // 60)} minutes "
            "from now before publishing",
        )
    if event.registration_closes_at is None or event.registration_closes_at <= now:
        raise HTTPException(409, "Set a future registration deadline before publishing")


async def publish_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    # Access comes first, so a refusal never describes someone else's event.
    if event.status == "REJECTED" and event.created_by_user_id != actor_id:
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    if event.status not in {"DRAFT", "REJECTED"}:
        raise HTTPException(409, "Only a draft or rejected event can be submitted")
    policy = await get_submission_policy(db, actor_id)
    set_publication_scope(event, policy)
    validate_publish_ready(event)
    now = datetime.now(UTC)
    _validate_publication_window(event, now, lead=MINIMUM_START_LEAD)
    await check_coordinators(db, event, actor_id)
    if policy.submission_mode == "APPROVAL_REQUIRED":
        request = EventApprovalRequest(
            event_id=event.id,
            submitted_by_user_id=actor_id,
            status="PENDING",
            submitted_at=now,
        )
        event.status = "PENDING_APPROVAL"
        event.approval_status = "PENDING"
        event.approval_requests.append(request)
        db.add(
            WorkflowEvent(
                topic="event_submission.REVIEW_REQUIRED",
                payload={"entity_id": str(event.id)},
            )
        )
    else:
        event.status = "OPEN"
        event.approval_status = "NOT_SUBMITTED"
        event.published_at = now
    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_SUBMITTED"
        if event.status == "PENDING_APPROVAL"
        else "EVENT_PUBLISHED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"status": event.status},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def review_event(
    db: AsyncSession, event_id: uuid.UUID, data: EventReviewInput, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    if event.status != "PENDING_APPROVAL":
        raise HTTPException(409, "Event is not awaiting approval")
    publication_requests = [
        item for item in event.approval_requests if item.request_type == "PUBLICATION"
    ]
    if not publication_requests:
        raise HTTPException(409, "Event approval request was not found")
    request = max(publication_requests, key=lambda row: row.submitted_at)
    await require_other_reviewer(
        db, actor_id, {event.created_by_user_id, request.submitted_by_user_id}
    )
    action = "APPROVED" if data.decision == "APPROVE" else "REJECTED"
    if action == "APPROVED":
        set_publication_scope(
            event, await get_submission_policy(db, event.created_by_user_id)
        )
        validate_publish_ready(event)
        _validate_publication_window(event, datetime.now(UTC))
        await check_coordinators(db, event, actor_id)
    now = datetime.now(UTC)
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
    event.approval_status = action
    event.status = "OPEN" if action == "APPROVED" else "REJECTED"
    if action == "APPROVED":
        event.published_at = now
    await capture(
        db,
        actor_user_id=actor_id,
        action=f"EVENT_{action}",
        entity_type="event",
        entity_id=event.id,
        changes={
            "request_id": str(request.id),
            "from": "PENDING_APPROVAL",
            "to": event.status,
        },
    )
    await mark_review_handled(db, "event_submission", event.id)
    decision_label = "approved" if action == "APPROVED" else "rejected"
    notification_body = f'YDF {decision_label} your event "{event.title}".'
    if action == "APPROVED":
        notification_body += " It is now published."
    if data.comment and data.comment.strip():
        notification_body += f" Reviewer comment: {data.comment.strip()}"
    await notify_recipients(
        db,
        NotificationSend(
            type=f"EVENT_{action}",
            category="EVENT",
            title=f"Event {decision_label} by YDF",
            body=notification_body,
            recipient_ids=[event.created_by_user_id],
            channels=["IN_APP", "EMAIL"],
            action_path=f"/dashboard/events/{event.id}",
            email_subject=subject_line(f"Event {decision_label}: {event.title}"),
            email_body=notification_body,
            idempotency_key=f"event-review:{request.id}:{action.lower()}",
        ),
        [event.created_by_user_id],
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def unpublish_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    if (
        event.status != "OPEN"
        or event.published_at is None
        or event.start_at is None
        or event.start_at <= datetime.now(UTC)
    ):
        raise HTTPException(409, "Only upcoming published events can be unpublished")
    if await protected_event_ids(db, [event.id]):
        raise HTTPException(
            409,
            "This event has registration history or event records. Use cancellation if the event will no longer take place.",
        )
    if any(request.status == "PENDING" for request in event.approval_requests):
        raise HTTPException(409, "Resolve the pending review before unpublishing")
    event.status = "DRAFT"
    event.approval_status = "NOT_SUBMITTED"
    event.published_at = None
    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_UNPUBLISHED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"status": event.status},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)
