import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events import repositories as event_repo
from app.modules.events.models import Event
from app.modules.events.services import events as event_service
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
)
from app.modules.files.services.files import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_any_actor_permission,
)
from app.modules.permissions.services import require_permission
from app.modules.service_hours import contributions, services
from app.modules.service_hours.schemas import (
    BadgeCelebrationAcknowledgedRead,
    MyServiceHoursRead,
    ServiceHourRecordRead,
    ServiceHourReviewInput,
)
from app.modules.users.models import User, UserProfile, UserStatus
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1", tags=["service hours and recognition"])


async def _event_for_manager(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID, *, lock: bool = False
):
    event = await event_repo.get_event(db, event_id, lock=lock)
    if event is None:
        raise HTTPException(404, "Event not found")
    await event_service.require_event_management_access(db, event, actor_id)
    return event


@router.get("/me/service-hours", response_model=ApiResponse[MyServiceHoursRead])
async def my_service_hours(
    response: Response,
    actor: User = Depends(require_permission("hours.read")),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[MyServiceHoursRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Service hours and badge progress retrieved successfully",
        data=await services.my_service_hours(session, actor.id, files, file_actor),
    )


@router.post(
    "/me/service-hours/awards/{award_id}/celebration",
    response_model=ApiResponse[BadgeCelebrationAcknowledgedRead],
)
async def acknowledge_my_badge_celebration(
    award_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("hours.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[BadgeCelebrationAcknowledgedRead]:
    response.headers["Cache-Control"] = "no-store"
    result = await services.acknowledge_badge_celebration(session, actor.id, award_id)
    return ApiResponse(
        message="Badge celebration acknowledged successfully",
        data=result,
    )


@router.get(
    "/events/{event_id}/participants/{registration_id}/service-hours",
    response_model=ApiResponse[ServiceHourRecordRead | None],
)
async def get_participant_service_hours(
    event_id: uuid.UUID,
    registration_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ServiceHourRecordRead | None]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await event_repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_service.event_visibility_context(
        session, actor.id
    )
    await event_service.require_event_visible(
        session, event, actor.id, is_admin=is_admin, can_review=can_review
    )
    participant = await event_service.read_event_participant(
        session, event, registration_id
    )
    return ApiResponse(
        message="Participant service hours retrieved successfully",
        data=await services.read_registration_hours(session, participant.id),
    )


@router.patch(
    "/events/{event_id}/participants/{registration_id}/service-hours",
    response_model=ApiResponse[ServiceHourRecordRead],
)
async def review_participant_service_hours(
    event_id: uuid.UUID,
    registration_id: uuid.UUID,
    data: ServiceHourReviewInput,
    response: Response,
    actor: User = Depends(require_permission("hours.verify")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ServiceHourRecordRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await _event_for_manager(session, event_id, actor.id, lock=True)
    result = await services.review_service_hours(
        session, event, registration_id, data, actor.id
    )
    message = (
        "Service hours verified successfully"
        if data.decision == "VERIFIED"
        else "Service hours rejected"
    )
    return ApiResponse(message=message, data=result)


@router.get(
    "/me/service-hours/contributions",
    response_model=ApiResponse[contributions.ContributionPage],
)
async def my_contributions(
    response: Response,
    offset: Annotated[int, Query(ge=0)] = 0,
    actor: User = Depends(require_permission("hours.read")),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return {"data": await contributions.contribution_view(db, None, actor.id, offset)}


@router.get("/events/{event_id}/coordinator-options")
async def coordinator_options(
    event_id: uuid.UUID,
    search: str = Query("", max_length=100),
    actor: User = Depends(require_permission("events.coordinators")),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, _ = await event_service.event_visibility_context(db, actor.id)
    if not is_admin and event.created_by_user_id != actor.id:
        raise HTTPException(404, "Event not found")
    # Scope checks use each candidate's live role and assignment.
    query = (
        select(User, UserProfile)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(
            User.deleted_at.is_(None),
            User.status == UserStatus.ACTIVE,
            User.id != event.created_by_user_id,
        )
        .order_by(User.username, User.id)
        .limit(20)
    )
    if search.strip():
        term = search.strip()
        query = query.where(
            or_(
                User.username.icontains(term, autoescape=True),
                User.email.icontains(term, autoescape=True),
                UserProfile.full_name.icontains(term, autoescape=True),
            )
        )
    # Eligibility is filtered in SQL before the limit.
    from app.modules.coordinators.models import (
        AdministrativeAreaCoordinatorAssignment,
        OrganizationCoordinatorAssignment,
    )
    from app.modules.coordinators.services.scope import live_assignment, role_exists
    from app.modules.organizations.models import Organization

    query = query.where(
        or_(
            select(OrganizationCoordinatorAssignment.user_id)
            .join(
                Organization,
                Organization.id == OrganizationCoordinatorAssignment.organization_id,
            )
            .where(
                OrganizationCoordinatorAssignment.user_id == User.id,
                live_assignment(OrganizationCoordinatorAssignment),
                Organization.status == "ACTIVE",
                role_exists(User.id, "CLUSTER_COORDINATOR").correlate(User),
            )
            .correlate(User)
            .exists(),
            select(AdministrativeAreaCoordinatorAssignment.user_id)
            .where(
                AdministrativeAreaCoordinatorAssignment.user_id == User.id,
                live_assignment(AdministrativeAreaCoordinatorAssignment),
                role_exists(User.id, "DZONGKHAG_COORDINATOR").correlate(User),
            )
            .correlate(User)
            .exists(),
        )
    )
    rows = (await db.execute(query)).all()
    return {
        "data": [
            {
                "id": str(user.id),
                "name": (
                    profile.full_name
                    if profile and profile.full_name
                    else user.username
                ),
                "email": user.email,
            }
            for user, profile in rows
        ]
    }


@router.get(
    "/events/{event_id}/coordinator-contributions",
    response_model=ApiResponse[contributions.ContributionPage],
)
async def event_contributions(
    event_id: uuid.UUID,
    response: Response,
    offset: Annotated[int, Query(ge=0)] = 0,
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "hours.verify", "events.update", "events.coordinators"
        )
    ),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    await event_service.require_event_management_access(db, event, actor.user_id)
    response.headers["Cache-Control"] = "no-store"
    return {"data": await contributions.contribution_view(db, event_id, None, offset)}


@router.post(
    "/events/{event_id}/coordinator-contributions",
    response_model=ApiResponse[contributions.ContributionReceipt],
)
async def assign_event_contributor(
    event_id: uuid.UUID,
    data: contributions.ContributorAssignment,
    actor: User = Depends(require_permission("events.update")),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id, with_for_update=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, _ = await event_service.event_visibility_context(db, actor.id)
    from app.modules.permissions.repositories import get_user_permission_codes

    if not is_admin and event.created_by_user_id != actor.id:
        raise HTTPException(404, "Event not found")
    if (
        data.manages_event is not None
        and "events.coordinators" not in await get_user_permission_codes(db, actor.id)
    ):
        raise HTTPException(403, "Missing permission to manage event coordinators.")
    record = await contributions.assign_contributor(
        db, event, data.email, actor.id, manages_event=data.manages_event
    )
    return {"data": {"id": record.id, "version": record.version}}


@router.put(
    "/me/service-hours/contributions/{event_id}",
    response_model=ApiResponse[contributions.ContributionReceipt],
)
async def submit_my_contribution(
    event_id: uuid.UUID,
    data: contributions.ContributionSubmission,
    actor: User = Depends(require_permission("hours.read")),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id, with_for_update=True)
    if event is None:
        raise HTTPException(404, "Coordinator contribution not found.")
    record = await contributions.change_contribution(
        db, event, actor.id, actor.id, data
    )
    return {"data": {"id": record.id, "version": record.version}}


@router.patch(
    "/events/{event_id}/coordinator-contributions/{user_id}",
    response_model=ApiResponse[contributions.ContributionReceipt],
)
async def review_coordinator_contribution(
    event_id: uuid.UUID,
    user_id: uuid.UUID,
    data: contributions.ContributionReview,
    actor: User = Depends(require_permission("hours.verify")),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id, with_for_update=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await event_service.require_event_management_access(db, event, actor.id)
    record = await contributions.change_contribution(
        db,
        event,
        user_id,
        actor.id,
        data,
        on_verified=services.award_service_hour_badges,
    )
    return {"data": {"id": record.id, "version": record.version}}
