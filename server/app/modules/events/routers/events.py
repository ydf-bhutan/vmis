import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories import events as events_repo
from app.modules.events.repositories import registrations as registrations_repo
from app.modules.events.repositories import reports as reports_repo
from app.modules.events.schemas import (
    EventDraftCreateInput,
    EventDraftInput,
    EventRead,
    EventSummary,
)
from app.modules.events.schemas.session import EventScheduleCheck
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services import event_drafts as event_drafts_service
from app.modules.events.services import (
    event_feedback_rules as event_feedback_rules_service,
)
from app.modules.events.services import event_lifecycle as event_lifecycle_service
from app.modules.events.services import event_publishing as event_publishing_service
from app.modules.events.services import event_views as event_views_service
from app.modules.events.services.event_files import event_attachment_url
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
    require_any_file_permission,
)
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.permissions.services import require_permission
from app.modules.permissions.services.authorization import get_current_user
from app.modules.service_hours.services.creator_credit import (
    creator_credit_eligible,
    creator_earns_hours,
)
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get("/summary", response_model=ApiResponse[EventSummary])
async def event_summary(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    scope: Literal["all", "mine"] = "all",
) -> ApiResponse[EventSummary]:
    response.headers["Cache-Control"] = "no-store"
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor.id
    )
    return ApiResponse(
        message="Event summary retrieved successfully",
        data=await events_repo.summary(
            session,
            actor_id=actor.id,
            is_admin=is_admin,
            can_review=can_review,
            mine=scope == "mine",
        ),
    )


@router.get("", response_model=PaginatedApiResponse[EventRead])
async def list_events(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    status_filter: Literal[
        "DRAFT",
        "PENDING_APPROVAL",
        "OPEN",
        "FULL",
        "REJECTED",
        "COMPLETED",
        "CANCELLED",
        "ARCHIVED",
    ]
    | None = Query(default=None, alias="status"),
    approval_status: Literal["NOT_SUBMITTED", "PENDING", "APPROVED", "REJECTED"]
    | None = None,
    event_type_ids: list[uuid.UUID] | None = Query(default=None, max_length=50),
    focus_area_ids: list[uuid.UUID] | None = Query(default=None, max_length=30),
    sdg_ids: list[uuid.UUID] | None = Query(default=None, max_length=30),
    gnh_pillar_ids: list[uuid.UUID] | None = Query(default=None, max_length=30),
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] | None = None,
    start_at_from: datetime | None = None,
    start_at_to: datetime | None = None,
    sort_by: Literal["start_at", "created_at"] = "start_at",
    sort_order: Literal["asc", "desc"] = "asc",
    scope: Literal["all", "mine"] = "all",
) -> PaginatedApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    if any(
        value is not None and (value.tzinfo is None or value.utcoffset() is None)
        for value in (start_at_from, start_at_to)
    ):
        raise HTTPException(422, "Date and time filters must include a time zone.")
    if (
        start_at_from is not None
        and start_at_to is not None
        and start_at_from > start_at_to
    ):
        raise HTTPException(422, "The start date/time range is invalid.")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor.id
    )
    events, meta = await events_repo.list_events(
        session,
        pagination,
        search=search,
        status=status_filter,
        approval_status=approval_status,
        event_type_ids=event_type_ids,
        focus_area_ids=focus_area_ids,
        sdg_ids=sdg_ids,
        gnh_pillar_ids=gnh_pillar_ids,
        participation_format=participation_format,
        start_at_from=start_at_from,
        start_at_to=start_at_to,
        sort_by=sort_by,
        sort_order=sort_order,
        actor_id=actor.id,
        is_admin=is_admin,
        can_review=can_review,
        mine=scope == "mine",
    )
    event_ids = [event.id for event in events]
    counts = await registrations_repo.participant_counts(session, event_ids)
    protected_ids = await event_lifecycle_service.protected_event_ids(
        session, event_ids
    )
    co_managed_ids = await access_repo.co_managed_event_ids(
        session, actor.id, event_ids
    )
    return PaginatedApiResponse(
        message="Events retrieved successfully",
        data=[
            event_views_service.event_read(
                event,
                registered_count=counts.get(event.id, (0, 0))[0],
                participated_count=counts.get(event.id, (0, 0))[1],
                has_protected_history=event.id in protected_ids,
                can_co_manage=event.id in co_managed_ids,
            )
            for event in events
        ],
        meta=meta,
    )


@router.post(
    "", response_model=ApiResponse[EventRead], status_code=status.HTTP_201_CREATED
)
async def create_event_draft(
    data: EventDraftCreateInput,
    response: Response,
    actor: User = Depends(require_permission("events.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event draft created successfully",
        data=await event_drafts_service.create_draft(
            session, data, actor.id, draft_id=data.draft_id
        ),
    )


@router.post("/schedule-check", response_model=ApiResponse[bool])
async def check_event_schedule(
    data: EventScheduleCheck,
    response: Response,
    actor: FileActor = Depends(
        require_any_file_permission("events.create", "events.update")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[bool]:
    response.headers["Cache-Control"] = "no-store"
    actor.require("events.update" if data.event_id else "events.create")
    await event_publishing_service.preview_event_schedule(session, data, actor.user_id)
    return ApiResponse(data=True)


@router.get("/calendar", response_model=ApiResponse[list[EventRead]])
async def event_calendar(
    response: Response,
    range_start: datetime = Query(),
    range_end: datetime = Query(),
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[EventRead]]:
    response.headers["Cache-Control"] = "no-store"
    if (
        range_start.utcoffset() is None
        or range_end.utcoffset() is None
        or range_end <= range_start
        or range_end - range_start > timedelta(days=366)
    ):
        raise HTTPException(
            422,
            "Provide timezone-aware range_start and range_end no more than 366 days apart",
        )
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor.id
    )
    events = await events_repo.list_calendar_events(
        session,
        range_start,
        range_end,
        actor_id=actor.id,
        is_admin=is_admin,
        can_review=can_review,
    )
    counts = await registrations_repo.participant_counts(
        session, [event.id for event in events]
    )
    return ApiResponse(
        message="Calendar events retrieved successfully",
        data=[
            event_views_service.event_read(
                event,
                registered_count=counts.get(event.id, (0, 0))[0],
                participated_count=counts.get(event.id, (0, 0))[1],
            )
            for event in events
        ],
    )


@router.get("/{event_id}", response_model=ApiResponse[EventRead])
async def get_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await events_repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor.id
    )
    if not await reports_repo.can_review_report(session, actor.id, event_id):
        await event_access_service.require_event_visible(
            session,
            event,
            actor.id,
            is_admin=is_admin,
            can_review=can_review,
            read_only=True,
        )
    (
        registered_count,
        withdrawn_count,
        participated_count,
        absent_count,
        attendance_review_count,
        gender_counts,
    ) = await registrations_repo.participant_summary_counts(session, event.id)
    _, present_gender_counts = await reports_repo.event_report_participant_counts(
        session, event.id
    )
    co_managed_ids = await access_repo.co_managed_event_ids(
        session, actor.id, [event.id]
    )
    return ApiResponse(
        message="Event retrieved successfully",
        data=event_views_service.event_read(
            event,
            registered_count=registered_count,
            withdrawn_count=withdrawn_count,
            participated_count=participated_count,
            absent_count=absent_count,
            attendance_review_count=attendance_review_count,
            creator_credit_eligible=participated_count > 0
            and await creator_credit_eligible(session, event.id),
            creator_earns_hours=await creator_earns_hours(session, event.id),
            gender_counts=gender_counts,
            present_gender_counts=present_gender_counts,
            feedback_questions_locked=await event_feedback_rules_service.feedback_questions_locked(
                session, event.id
            ),
            can_co_manage=event.id in co_managed_ids,
        ),
    )


@router.get(
    "/{event_id}/attachments/{file_id}/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_event_attachment_download_url(
    event_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    user: User = Depends(get_current_user),
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[DownloadResponse]:
    response.headers["Cache-Control"] = "no-store"
    download = await event_attachment_url(
        session, files, actor, event_id=event_id, file_id=file_id, user_id=user.id
    )
    return ApiResponse(
        message="Event attachment download URL created successfully",
        data=download,
    )


@router.put("/{event_id}", response_model=ApiResponse[EventRead])
async def update_event_draft(
    event_id: uuid.UUID,
    data: EventDraftInput,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await event_drafts_service.update_draft(session, event_id, data, actor.id)
    return ApiResponse(
        message=(
            "Event changes submitted for approval"
            if event.change_request_pending
            else "Rejected event changes saved successfully"
            if event.status == "REJECTED"
            else "Event details updated successfully"
            if event.published_at is not None
            else "Event draft updated successfully"
        ),
        data=event,
    )


@router.delete("/{event_id}", response_model=ApiResponse[None])
async def delete_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.delete")),
    session: AsyncSession = Depends(get_db),
    drafts_only: bool = False,
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await event_lifecycle_service.delete_event(
        session, event_id, actor.id, drafts_only=drafts_only
    )
    return ApiResponse(message="Event deleted successfully", data=None)
