import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.events.schemas import (
    EventMyParticipationRead,
    EventMyParticipationSummaryRead,
    EventOpportunityRead,
    EventRegistrationResult,
    EventVolunteerDetailRead,
    EventWithdrawalInput,
)
from app.modules.events.services import opportunities as opportunities_service
from app.modules.events.services import participants as participants_service
from app.modules.events.services import participation as participation_service
from app.modules.events.services import registrations as registrations_service
from app.modules.events.services.participant_avatars import participant_avatar_url
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import get_file_actor, get_file_service
from app.modules.files.services.files import FileService
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get(
    "/my-participation",
    response_model=PaginatedApiResponse[EventMyParticipationRead],
)
async def my_event_participation(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    period: Literal["ALL", "UPCOMING", "COMPLETED"] = Query(default="ALL"),
    search: str | None = Query(default=None, max_length=255),
) -> PaginatedApiResponse[EventMyParticipationRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await participation_service.list_my_participation(
        session, actor.id, pagination, period=period, search=search
    )
    return PaginatedApiResponse(
        message="Your event participation retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get(
    "/my-participation/summary",
    response_model=ApiResponse[EventMyParticipationSummaryRead],
)
async def my_event_participation_summary(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventMyParticipationSummaryRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await participation_service.my_participation_summary(session, actor.id)
    )


@router.get(
    "/{event_id}/volunteer-view",
    response_model=ApiResponse[EventVolunteerDetailRead],
)
async def volunteer_event_detail(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
) -> ApiResponse[EventVolunteerDetailRead]:
    response.headers["Cache-Control"] = "no-store"
    detail = await opportunities_service.volunteer_event_detail(
        session, event_id, actor.id
    )
    if detail.registered_count:
        for (
            user_id,
            file_id,
        ) in await participants_service.participant_avatar_candidates(
            session, event_id, file_actor
        ):
            try:
                url = await participant_avatar_url(
                    session, user_id, file_id, file_actor, files
                )
            except HTTPException:
                continue
            if url:
                detail.participant_avatar_urls.append(url)
    return ApiResponse(
        message="Volunteer event details retrieved successfully",
        data=detail,
    )


@router.get("/saved", response_model=PaginatedApiResponse[EventOpportunityRead])
async def saved_volunteer_events(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] | None = None,
) -> PaginatedApiResponse[EventOpportunityRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await opportunities_service.list_volunteer_opportunities(
        session,
        actor.id,
        pagination,
        search,
        saved_only=True,
        participation_format=participation_format,
    )
    return PaginatedApiResponse(
        message="Saved volunteer events retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get("/opportunities", response_model=PaginatedApiResponse[EventOpportunityRead])
async def volunteer_event_opportunities(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] | None = None,
    audience: Literal["ALL", "DESIGNATED", "ORGANIZATION"] = Query(default="ALL"),
) -> PaginatedApiResponse[EventOpportunityRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await opportunities_service.list_volunteer_opportunities(
        session,
        actor.id,
        pagination,
        search,
        audience=audience,
        participation_format=participation_format,
    )
    return PaginatedApiResponse(
        message="Event opportunities retrieved successfully",
        data=data,
        meta=meta,
    )


@router.post("/{event_id}/saved", response_model=ApiResponse[None])
async def save_volunteer_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await opportunities_service.save_volunteer_event(session, event_id, actor.id)
    return ApiResponse(message="Event saved successfully", data=None)


@router.delete("/{event_id}/saved", response_model=ApiResponse[None])
async def unsave_volunteer_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await opportunities_service.unsave_volunteer_event(session, event_id, actor.id)
    return ApiResponse(message="Event removed from saved events", data=None)


@router.post(
    "/{event_id}/registrations",
    response_model=ApiResponse[EventRegistrationResult],
    status_code=status.HTTP_201_CREATED,
)
async def register_for_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.create")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[EventRegistrationResult]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Registered for event successfully",
        data=await registrations_service.register_for_event(
            session, event_id, actor.id, settings=settings
        ),
    )


@router.post(
    "/{event_id}/registrations/waitlist",
    response_model=ApiResponse[EventRegistrationResult],
    status_code=status.HTTP_201_CREATED,
)
async def join_event_waitlist(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.create")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[EventRegistrationResult]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Joined event waitlist",
        data=await registrations_service.register_for_event(
            session, event_id, actor.id, settings=settings, join_waitlist=True
        ),
    )


@router.delete("/{event_id}/registrations/me", response_model=ApiResponse[None])
async def cancel_my_event_registration(
    event_id: uuid.UUID,
    data: EventWithdrawalInput,
    response: Response,
    actor: User = Depends(require_permission("registrations.cancel")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await registrations_service.cancel_my_registration(
        session, event_id, actor.id, data.reason, settings=settings
    )
    return ApiResponse(message="Event registration cancelled", data=None)
