import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events import repositories as event_repo
from app.modules.events.services import events as event_service
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
)
from app.modules.files.services.files import FileService
from app.modules.permissions.services import require_permission
from app.modules.service_hours import services
from app.modules.service_hours.schemas import (
    BadgeCelebrationAcknowledgedRead,
    MyServiceHoursRead,
    ServiceHourRecordRead,
    ServiceHourReviewInput,
)
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1", tags=["service hours and recognition"])


async def _event_for_manager(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
):
    event = await event_repo.get_event(db, event_id)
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
    event_service.require_event_visible(
        event, actor.id, is_admin=is_admin, can_review=can_review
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
    event = await _event_for_manager(session, event_id, actor.id)
    result = await services.review_service_hours(
        session, event, registration_id, data, actor.id
    )
    message = (
        "Service hours verified successfully"
        if data.decision == "VERIFIED"
        else "Service hours rejected"
    )
    return ApiResponse(message=message, data=result)
