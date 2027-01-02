import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventApprovalRequest,
    EventFeedback,
    EventRegistration,
)
from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories.events import get_event
from app.modules.events.schemas import (
    EventDraftInput,
    EventFeedbackQuestion,
    EventRead,
    EventSessionInput,
)
from app.modules.events.services.event_access import require_event_management_access
from app.modules.events.services.event_draft_fields import apply_input
from app.modules.events.services.event_edit_notices import notify_volunteers_of_edit
from app.modules.events.services.event_edits import (
    APPROVAL_REQUIRED_EVENT_FIELDS,
    audit_event_edit,
    audit_event_values,
    changed_approval_fields,
    event_change_current_values,
    same_event_field,
    validate_published_edit,
)
from app.modules.events.services.event_policies import (
    apply_audience_policy,
    get_submission_policy,
)
from app.modules.events.services.event_publishing import validate_publish_ready
from app.modules.events.services.event_views import event_read
from app.modules.onboarding.models import WorkflowEvent
from app.modules.service_hours.models import ServiceHourRecord
from app.modules.service_hours.services.service_hours import verify_attendance_hours


async def create_draft(
    db: AsyncSession,
    data: EventDraftInput,
    actor_id: uuid.UUID,
    *,
    draft_id: uuid.UUID | None = None,
) -> EventRead:
    if draft_id is not None:
        # A lost create response can be retried with the same ID. Serialize the
        # initial lookup as there is no event row to lock before creation.
        await db.execute(
            select(
                func.pg_advisory_xact_lock(func.hashtextextended(str(draft_id), 122))
            )
        )
        existing = await get_event(db, draft_id)
        if existing is not None:
            if existing.created_by_user_id != actor_id:
                raise HTTPException(409, "This draft ID is already in use")
            return event_read(existing)
    data = apply_audience_policy(data, await get_submission_policy(db, actor_id))
    event = Event(
        id=draft_id or uuid.uuid4(),
        title=data.title,
        event_type_id=data.event_type_id,
        created_by_user_id=actor_id,
        skill_links=[],
        focus_area_links=[],
        sdg_links=[],
        gnh_pillar_links=[],
        organization_links=[],
        dzongkhag_links=[],
        audience_user_links=[],
        file_links=[],
        sessions=[],
    )
    db.add(event)
    try:
        await db.flush()
        await apply_input(db, event, data, actor_id)
        await capture(
            db,
            actor_user_id=actor_id,
            action="EVENT_CREATED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={"status": event.status, "session_count": len(event.sessions)},
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "The event could not be saved because a related record changed"
        ) from None
    except BaseException:
        await db.rollback()
        raise
    saved = await get_event(db, event.id)
    assert saved is not None
    return event_read(saved)


async def _update_open_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventDraftInput,
    actor_id: uuid.UUID,
    event: Event,
    before_edit: dict[str, Any],
    can_co_manage: bool,
) -> EventRead:
    now = datetime.now(UTC)
    if event.start_at is None or event.start_at <= now:
        raise HTTPException(
            409, "Published events can only be edited before they start"
        )
    pending_change = next(
        (
            request
            for request in event.approval_requests
            if request.request_type == "CHANGE" and request.status == "PENDING"
        ),
        None,
    )
    if pending_change is not None:
        raise HTTPException(
            409, "Resolve the pending event change request before editing again"
        )
    await validate_published_edit(db, event, data, now, actor_id)
    protected_changes = (
        changed_approval_fields(event, data)
        if event.approval_status == "APPROVED"
        else []
    )
    if not same_event_field(
        "feedback_questions",
        event.feedback_questions or [],
        data.feedback_questions,
    ):
        feedback_count = await db.scalar(
            select(func.count(EventFeedback.id)).where(
                EventFeedback.event_id == event.id
            )
        )
        if feedback_count:
            raise HTTPException(
                409,
                "Feedback questions are locked because a volunteer has responded",
            )
    service_hours_changed = data.service_hours != event.service_hours
    service_hours_requires_approval = service_hours_changed and any(
        field in protected_changes
        for field in ("start_at", "end_at", "timezone_name", "sessions")
    )
    if service_hours_requires_approval:
        protected_changes.append("service_hours")
    if service_hours_changed:
        verified_count = await db.scalar(
            select(func.count(ServiceHourRecord.id)).where(
                ServiceHourRecord.event_id == event.id,
                ServiceHourRecord.status == "VERIFIED",
            )
        )
        if verified_count:
            raise HTTPException(
                409,
                "Credited service hours cannot change after volunteer hours are verified",
            )
    try:
        if protected_changes:
            current_values = event_change_current_values(event)
            safe_data = data.model_copy(
                update={
                    **{
                        field: current_values[field]
                        for field in APPROVAL_REQUIRED_EVENT_FIELDS
                    },
                    "sessions": [
                        EventSessionInput.model_validate(session)
                        for session in current_values["sessions"]
                    ],
                    "feedback_questions": [
                        EventFeedbackQuestion.model_validate(question)
                        for question in current_values["feedback_questions"]
                    ],
                    **(
                        {"service_hours": event.service_hours}
                        if service_hours_requires_approval
                        else {}
                    ),
                    "skill_ids": [link.skill_id for link in event.skill_links],
                    "focus_area_ids": [
                        link.focus_area_id for link in event.focus_area_links
                    ],
                    "sdg_ids": [link.sdg_id for link in event.sdg_links],
                    "gnh_pillar_ids": [
                        link.gnh_pillar_id for link in event.gnh_pillar_links
                    ],
                    "attachment_file_ids": [link.file_id for link in event.file_links],
                    "banner_file_id": event.banner_file_id,
                    "banner_theme": event.banner_theme,
                }
            )
            await apply_input(db, event, safe_data, actor_id)
            validate_publish_ready(event)
            request = EventApprovalRequest(
                event_id=event.id,
                submitted_by_user_id=actor_id,
                request_type="CHANGE",
                proposed_data=data.model_dump(mode="json"),
                status="PENDING",
                submitted_at=now,
            )
            event.approval_requests.append(request)
            await db.flush()
            await capture(
                db,
                actor_user_id=actor_id,
                action="EVENT_CHANGE_REQUESTED",
                entity_type="event",
                entity_id=event.id,
                target={"name": event.title},
                changes={
                    "request_id": str(request.id),
                    "changed_fields": protected_changes,
                },
            )
            db.add(
                WorkflowEvent(
                    topic="event_change.REVIEW_REQUIRED",
                    payload={
                        "entity_id": str(request.id),
                        "reference": str(event.id),
                    },
                )
            )
        else:
            await apply_input(db, event, data, actor_id)
            validate_publish_ready(event)
        if (
            service_hours_changed
            and not service_hours_requires_approval
            and data.service_hours is not None
        ):
            registrations = (
                await db.scalars(
                    select(EventRegistration).where(
                        EventRegistration.event_id == event.id,
                        EventRegistration.status == "REGISTERED",
                        EventRegistration.attendance_status == "PRESENT",
                    )
                )
            ).all()
            for registration in registrations:
                await verify_attendance_hours(db, event, registration, actor_id)
        await audit_event_edit(db, event, actor_id, before_edit)
        await notify_volunteers_of_edit(db, event, actor_id, before_edit)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "The event could not be updated because a related record changed"
        ) from None
    except BaseException:
        await db.rollback()
        raise
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved, can_co_manage=can_co_manage)


async def update_draft(
    db: AsyncSession, event_id: uuid.UUID, data: EventDraftInput, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    if event.status == "REJECTED" and event.created_by_user_id != actor_id:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    before_edit = audit_event_values(event)
    can_co_manage = actor_id != event.created_by_user_id and bool(
        await access_repo.co_managed_event_ids(db, actor_id, [event.id])
    )
    if can_co_manage:
        # Delegated managers can edit details within the existing audience.
        current = event_change_current_values(event)
        data = data.model_copy(
            update={
                field: current[field]
                for field in (
                    "visibility_scope",
                    "audience_user_ids",
                    "organization_ids",
                    "dzongkhag_ids",
                )
            }
        )
    else:
        data = apply_audience_policy(data, await get_submission_policy(db, actor_id))
    if event.status == "OPEN":
        return await _update_open_event(
            db, event_id, data, actor_id, event, before_edit, can_co_manage
        )
    if event.status not in {"DRAFT", "REJECTED"}:
        raise HTTPException(409, "Only draft or rejected events can be edited")
    feedback_questions_locked = bool(
        await db.scalar(
            select(func.count(EventFeedback.id)).where(
                EventFeedback.event_id == event.id
            )
        )
    )
    if feedback_questions_locked and [
        question.model_dump(mode="json") for question in data.feedback_questions
    ] != (event.feedback_questions or []):
        raise HTTPException(
            409, "Feedback questions are locked because a volunteer has responded"
        )
    try:
        await apply_input(db, event, data, actor_id)
        await audit_event_edit(db, event, actor_id, before_edit)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "The event could not be updated because a related record changed"
        ) from None
    except BaseException:
        await db.rollback()
        raise
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved, feedback_questions_locked=feedback_questions_locked)
