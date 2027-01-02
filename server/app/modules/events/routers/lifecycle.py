import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events.schemas import (
    EventCancelInput,
    EventChangeRequestRead,
    EventChangeReviewInput,
    EventRead,
    EventReviewInput,
    EventServiceHoursInput,
)
from app.modules.events.services import (
    event_change_requests as event_change_requests_service,
)
from app.modules.events.services import event_lifecycle as event_lifecycle_service
from app.modules.events.services import event_publishing as event_publishing_service
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.put(
    "/{event_id}/service-hours",
    response_model=ApiResponse[EventRead],
)
async def update_event_service_hours(
    event_id: uuid.UUID,
    data: EventServiceHoursInput,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event service hours updated successfully",
        data=await event_lifecycle_service.update_event_service_hours(
            session, event_id, data, actor.id
        ),
    )


@router.get(
    "/{event_id}/change-request",
    response_model=ApiResponse[EventChangeRequestRead | None],
)
async def get_event_change_request(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventChangeRequestRead | None]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event change request retrieved successfully",
        data=await event_change_requests_service.get_event_change_request(
            session, event_id, actor.id
        ),
    )


@router.post(
    "/{event_id}/change-request/review",
    response_model=ApiResponse[EventRead],
)
async def review_event_change_request(
    event_id: uuid.UUID,
    data: EventChangeReviewInput,
    response: Response,
    actor: User = Depends(require_permission("events.approve")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event change request review saved successfully",
        data=await event_change_requests_service.review_event_change_request(
            session, event_id, data, actor.id
        ),
    )


@router.post("/{event_id}/publish", response_model=ApiResponse[EventRead])
async def publish_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.publish")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await event_publishing_service.publish_event(session, event_id, actor.id)
    message = (
        "Event submitted for approval"
        if event.status == "PENDING_APPROVAL"
        else "Event published successfully"
    )
    return ApiResponse(message=message, data=event)


@router.post("/{event_id}/unpublish", response_model=ApiResponse[EventRead])
async def unpublish_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.publish")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event unpublished successfully",
        data=await event_publishing_service.unpublish_event(
            session, event_id, actor.id
        ),
    )


@router.post("/{event_id}/registration/close", response_model=ApiResponse[EventRead])
async def close_event_registration(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Registration closed",
        data=await event_lifecycle_service.close_event_registration(
            session, event_id, actor.id
        ),
    )


@router.post("/{event_id}/registration/reopen", response_model=ApiResponse[EventRead])
async def reopen_event_registration(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Registration reopened",
        data=await event_lifecycle_service.reopen_event_registration(
            session, event_id, actor.id
        ),
    )


@router.post("/{event_id}/review", response_model=ApiResponse[EventRead])
async def review_event(
    event_id: uuid.UUID,
    data: EventReviewInput,
    response: Response,
    actor: User = Depends(require_permission("events.approve")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event review saved successfully",
        data=await event_publishing_service.review_event(
            session, event_id, data, actor.id
        ),
    )


@router.post("/{event_id}/cancel", response_model=ApiResponse[EventRead])
async def cancel_event(
    event_id: uuid.UUID,
    data: EventCancelInput,
    response: Response,
    actor: User = Depends(require_permission("events.cancel")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event cancelled successfully",
        data=await event_lifecycle_service.cancel_event(
            session, event_id, data, actor.id
        ),
    )


@router.post("/{event_id}/archive", response_model=ApiResponse[EventRead])
async def archive_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.archive")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event records finalized",
        data=await event_lifecycle_service.archive_event(session, event_id, actor.id),
    )
