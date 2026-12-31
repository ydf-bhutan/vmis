import uuid
from collections.abc import Awaitable, Callable

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.coordinators.services.scope import (
    area_scope,
    organization_scope,
    role_exists,
)
from app.modules.events.models import Event, EventRegistration
from app.modules.service_hours.models import (
    CoordinatorServiceAction,
    CoordinatorServiceContribution,
)
from app.modules.service_hours.schemas.contribution import (
    ContributionReview,
    ContributionSubmission,
)
from app.modules.service_hours.services.contribution_notices import (
    tell_contributor,
    tell_hours_decision,
    tell_hours_reviewers,
    tell_removed_manager,
)
from app.modules.service_hours.services.contribution_views import (
    accepts_contributions,
    contribution_window_open,
)
from app.modules.service_hours.services.credit_windows import (
    contribution_windows,
    duration,
)
from app.modules.users.models import User, UserStatus

Contribution = CoordinatorServiceContribution


def _audit_state(record: Contribution) -> dict[str, str | bool | int]:
    return {
        "status": record.status,
        "version": record.version,
        "manages_event": record.manages_event,
        "hours": format(duration(contribution_windows(record)), ".2f"),
        "interval_count": len(record.intervals),
    }


async def append_history(
    db: AsyncSession,
    record: Contribution,
    actor_id: uuid.UUID,
    *,
    action: str,
    before: dict[str, str | bool | int] | None = None,
) -> None:
    db.add(
        CoordinatorServiceAction(
            contribution_id=record.id,
            actor_user_id=actor_id,
            status=record.status,
            version=record.version,
            snapshot={
                "description": record.description,
                "feedback": record.feedback,
                "intervals": record.intervals,
                "manages_event": record.manages_event,
            },
        )
    )
    await capture(
        db,
        actor_user_id=actor_id,
        action=action,
        entity_type="coordinator_service_contribution",
        entity_id=record.id,
        changes={"before": before, "after": _audit_state(record)},
    )


async def assign_contributor(
    db: AsyncSession,
    event: Event,
    user_id: uuid.UUID,
    actor_id: uuid.UUID,
    *,
    manages_event: bool | None = None,
) -> Contribution:
    if manages_event is not False and not accepts_contributions(
        event.status, event.published_at, event.cancelled_at
    ):
        raise HTTPException(
            409, "Contributors can only be added to published, uncancelled events."
        )
    candidate = select(User.id).where(
        User.id == user_id,
        User.deleted_at.is_(None),
        User.status == UserStatus.ACTIVE,
    )
    if manages_event is None:
        candidate = candidate.where(
            or_(
                role_exists(User.id, "CLUSTER_COORDINATOR"),
                role_exists(User.id, "DZONGKHAG_COORDINATOR"),
            )
        )
    if await db.scalar(candidate) is None:
        raise HTTPException(404, "That person is not an active coordinator.")
    if manages_event is True and not await db.scalar(
        select(or_(organization_scope(user_id).exists(), area_scope(user_id).exists()))
    ):
        raise HTTPException(404, "That person has no active coordinator assignment.")
    existing = await db.scalar(
        select(Contribution)
        .where(Contribution.event_id == event.id, Contribution.user_id == user_id)
        .with_for_update()
    )
    if manages_event is not None and user_id == event.created_by_user_id:
        raise HTTPException(409, "The event creator already coordinates this event.")
    if manages_event and (existing is None or not existing.manages_event):
        from app.modules.events.services.scheduling import schedule_conflict

        await db.refresh(event, attribute_names=["sessions"])
        conflict = await schedule_conflict(
            db, event.id, event, user_id, personal=user_id == actor_id
        )
        if conflict:
            raise HTTPException(409, conflict)
    if existing is not None:
        if manages_event is not None and existing.manages_event != manages_event:
            before = _audit_state(existing)
            existing.manages_event = manages_event
            existing.version += 1
            await append_history(
                db,
                existing,
                actor_id,
                before=before,
                action="EVENT_MANAGEMENT_GRANTED"
                if manages_event
                else "EVENT_MANAGEMENT_REVOKED",
            )
            if manages_event:
                await tell_contributor(db, event, existing, actor_id)
            else:
                await tell_removed_manager(db, event, existing, actor_id)
            await db.commit()
        return existing
    if manages_event is False:
        raise HTTPException(404, "Event coordinator not found.")
    # Callers hold the event row lock, as registration does, so this cannot race.
    if await db.scalar(
        select(
            select(EventRegistration.id)
            .where(
                EventRegistration.event_id == event.id,
                EventRegistration.volunteer_user_id == user_id,
                EventRegistration.status.in_(("REGISTERED", "WAITLISTED")),
            )
            .exists()
        )
    ):
        raise HTTPException(
            409,
            "This coordinator is registered as a participant. "
            "They need to withdraw before joining the event team.",
        )
    record = Contribution(
        event_id=event.id, user_id=user_id, manages_event=bool(manages_event)
    )
    db.add(record)
    await db.flush()
    await append_history(db, record, actor_id, action="CONTRIBUTOR_ASSIGNED")
    await tell_contributor(db, event, record, actor_id)
    await db.commit()
    return record


async def change_contribution(
    db: AsyncSession,
    event: Event,
    user_id: uuid.UUID,
    actor_id: uuid.UUID,
    data: ContributionSubmission | ContributionReview,
    on_verified: Callable[[AsyncSession, uuid.UUID], Awaitable[None]] | None = None,
) -> Contribution:
    """Submit or review a contribution.

    ``on_verified`` runs in the same transaction after a reviewer verifies the
    hours, so recognition that depends on them is committed atomically.
    """
    record = await db.scalar(
        select(Contribution)
        .where(
            Contribution.event_id == event.id,
            Contribution.user_id == user_id,
        )
        .with_for_update()
    )
    if record is None:
        raise HTTPException(404, "Coordinator contribution not found.")
    if isinstance(data, ContributionReview) and actor_id == user_id:
        raise HTTPException(403, "Another reviewer must review your contribution.")
    if not contribution_window_open(
        event.status, event.published_at, event.cancelled_at, event.end_at
    ):
        raise HTTPException(
            409, "Contributions require a published, uncancelled event that has ended."
        )
    description: str | None
    if isinstance(data, ContributionSubmission):
        if actor_id != user_id:
            raise HTTPException(403, "Only the contributor can submit these hours.")
        status = "PENDING"
        intervals = [item.model_dump(mode="json") for item in data.intervals]
        description = data.description
        feedback = None
        allowed = {"ASSIGNED", "CHANGES_REQUESTED"}
    else:
        status, intervals, description = (
            data.decision,
            record.intervals,
            record.description,
        )
        feedback = data.feedback or None
        if status != "VERIFIED" and not feedback:
            raise HTTPException(422, "Provide feedback for this decision.")
        allowed = {"PENDING"}
    if record.version == data.version + 1 and (
        record.status,
        record.intervals,
        record.description,
        record.feedback,
    ) == (status, intervals, description, feedback):
        last_actor = await db.scalar(
            select(CoordinatorServiceAction.actor_user_id).where(
                CoordinatorServiceAction.contribution_id == record.id,
                CoordinatorServiceAction.version == record.version,
            )
        )
        if last_actor == actor_id:
            return record
    if record.version != data.version or record.status not in allowed:
        raise HTTPException(
            409, "This contribution has changed. Reload it before trying again."
        )
    before = _audit_state(record)
    record.status, record.intervals, record.description, record.feedback = (
        status,
        intervals,
        description,
        feedback,
    )
    record.version += 1
    if isinstance(data, ContributionSubmission):
        action = (
            "CONTRIBUTION_RESUBMITTED"
            if before["status"] == "CHANGES_REQUESTED"
            else "CONTRIBUTION_SUBMITTED"
        )
    else:
        action = f"CONTRIBUTION_{status}"
    await append_history(db, record, actor_id, action=action, before=before)
    if status == "VERIFIED" and on_verified is not None:
        await db.flush()
        await on_verified(db, user_id)
    if isinstance(data, ContributionSubmission):
        await tell_hours_reviewers(db, event, record)
    else:
        await tell_hours_decision(db, event, record)
    await db.commit()
    return record
