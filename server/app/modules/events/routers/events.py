import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events import repositories as repo
from app.modules.events.schemas import (
    EventAttendanceQrs,
    EventAttendanceScanInput,
    EventAttendanceScanRead,
    EventAttendanceUpdateInput,
    EventCancelInput,
    EventCertificateRead,
    EventDraftInput,
    EventFeedbackInput,
    EventFeedbackRead,
    EventMyFeedbackRead,
    EventMyParticipationRead,
    EventOpportunityRead,
    EventRead,
    EventRegistrationRead,
    EventRegistrationResult,
    EventReportInput,
    EventReportRead,
    EventReviewInput,
    EventSubmissionPolicy,
    EventSummary,
    EventVolunteerDetailRead,
    EventWithdrawalInput,
)
from app.modules.events.schemas.event import EventEditorOptions
from app.modules.events.services import events as service
from app.modules.events.services.options import editor_options
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
    require_any_file_permission,
)
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.permissions.services import require_permission
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get("/options", response_model=ApiResponse[EventEditorOptions])
async def options(
    _: FileActor = Depends(
        require_any_file_permission("events.read", "events.create", "events.update")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventEditorOptions]:
    return ApiResponse(data=await editor_options(session))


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
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    data, meta = await service.list_my_participation(
        session, actor.id, pagination, period=period, search=search
    )
    return PaginatedApiResponse(
        message="Your event participation retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get(
    "/my-feedback",
    response_model=PaginatedApiResponse[EventMyFeedbackRead],
)
async def my_event_feedback(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[EventMyFeedbackRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    data, meta = await service.list_my_event_feedback(session, actor.id, pagination)
    return PaginatedApiResponse(
        message="Your completed event feedback retrieved successfully",
        data=data,
        meta=meta,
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
) -> ApiResponse[EventVolunteerDetailRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    return ApiResponse(
        message="Volunteer event details retrieved successfully",
        data=await service.volunteer_event_detail(session, event_id, actor.id),
    )


@router.get(
    "/{event_id}/feedback",
    response_model=PaginatedApiResponse[EventFeedbackRead],
)
async def event_feedback(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[EventFeedbackRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await service.list_event_feedback(
        session, event_id, actor.id, pagination
    )
    return PaginatedApiResponse(
        message="Event feedback retrieved successfully", data=data, meta=meta
    )


@router.put(
    "/{event_id}/feedback/me",
    response_model=ApiResponse[EventFeedbackRead],
)
async def submit_my_event_feedback(
    event_id: uuid.UUID,
    data: EventFeedbackInput,
    response: Response,
    actor: User = Depends(require_permission("registrations.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventFeedbackRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    return ApiResponse(
        message="Event feedback submitted successfully",
        data=await service.submit_event_feedback(session, event_id, data, actor.id),
    )


@router.get("/saved", response_model=PaginatedApiResponse[EventOpportunityRead])
async def saved_volunteer_events(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
) -> PaginatedApiResponse[EventOpportunityRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    data, meta = await service.list_volunteer_opportunities(
        session, actor.id, pagination, search, saved_only=True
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
    audience: Literal["ALL", "DESIGNATED", "ORGANIZATION"] = Query(default="ALL"),
) -> PaginatedApiResponse[EventOpportunityRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    data, meta = await service.list_volunteer_opportunities(
        session,
        actor.id,
        pagination,
        search,
        audience=audience,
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
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    await service.save_volunteer_event(session, event_id, actor.id)
    return ApiResponse(message="Event saved successfully", data=None)


@router.delete("/{event_id}/saved", response_model=ApiResponse[None])
async def unsave_volunteer_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    await service.unsave_volunteer_event(session, event_id, actor.id)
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
) -> ApiResponse[EventRegistrationResult]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Registered for event successfully",
        data=await service.register_for_event(session, event_id, actor.id),
    )


@router.delete("/{event_id}/registrations/me", response_model=ApiResponse[None])
async def cancel_my_event_registration(
    event_id: uuid.UUID,
    data: EventWithdrawalInput,
    response: Response,
    actor: User = Depends(require_permission("registrations.cancel")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    await service.cancel_my_registration(session, event_id, actor.id, data.reason)
    return ApiResponse(message="Event registration cancelled", data=None)


@router.get(
    "/{event_id}/participants",
    response_model=PaginatedApiResponse[EventRegistrationRead],
)
async def event_participants(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"] | None = None,
    registration_status: Literal["REGISTERED", "CANCELLED"] | None = None,
) -> PaginatedApiResponse[EventRegistrationRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    service.require_event_visible(
        event, actor.id, is_admin=is_admin, can_review=can_review
    )
    participants, meta = await service.list_event_participants(
        session,
        event,
        pagination,
        search=search,
        attendance_status=attendance_status,
        registration_status=registration_status,
    )
    return PaginatedApiResponse(
        message="Event participants retrieved successfully",
        data=participants,
        meta=meta,
    )


@router.patch(
    "/{event_id}/participants/{registration_id}/attendance",
    response_model=ApiResponse[EventRegistrationRead],
)
async def update_participant_attendance(
    event_id: uuid.UUID,
    registration_id: uuid.UUID,
    data: EventAttendanceUpdateInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRegistrationRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    await service.require_event_management_access(session, event, actor.id)
    return ApiResponse(
        message="Participant attendance updated successfully",
        data=await service.update_participant_attendance(
            session, event, registration_id, data, actor.id
        ),
    )


@router.get("/summary", response_model=ApiResponse[EventSummary])
async def event_summary(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSummary]:
    response.headers["Cache-Control"] = "no-store"
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    return ApiResponse(
        message="Event summary retrieved successfully",
        data=await repo.summary(
            session,
            actor_id=actor.id,
            is_admin=is_admin,
            can_review=can_review,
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
    sort_by: Literal["start_at", "created_at"] = "start_at",
    sort_order: Literal["asc", "desc"] = "asc",
) -> PaginatedApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    events, meta = await repo.list_events(
        session,
        pagination,
        search=search,
        status=status_filter,
        approval_status=approval_status,
        sort_by=sort_by,
        sort_order=sort_order,
        actor_id=actor.id,
        is_admin=is_admin,
        can_review=can_review,
    )
    counts = await repo.participant_counts(session, [event.id for event in events])
    return PaginatedApiResponse(
        message="Events retrieved successfully",
        data=[
            service.event_read(
                event,
                registered_count=counts.get(event.id, (0, 0))[0],
                participated_count=counts.get(event.id, (0, 0))[1],
            )
            for event in events
        ],
        meta=meta,
    )


@router.post(
    "", response_model=ApiResponse[EventRead], status_code=status.HTTP_201_CREATED
)
async def create_event_draft(
    data: EventDraftInput,
    response: Response,
    actor: User = Depends(require_permission("events.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event draft created successfully",
        data=await service.create_draft(session, data, actor.id),
    )


@router.get("/submission-policy", response_model=ApiResponse[EventSubmissionPolicy])
async def event_submission_policy(
    response: Response,
    actor: User = Depends(require_permission("events.publish")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSubmissionPolicy]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event submission policy retrieved successfully",
        data=await service.get_submission_policy(session, actor.id),
    )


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
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    events = await repo.list_calendar_events(
        session,
        range_start,
        range_end,
        actor_id=actor.id,
        is_admin=is_admin,
        can_review=can_review,
    )
    counts = await repo.participant_counts(session, [event.id for event in events])
    return ApiResponse(
        message="Calendar events retrieved successfully",
        data=[
            service.event_read(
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
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    service.require_event_visible(
        event, actor.id, is_admin=is_admin, can_review=can_review
    )
    counts = await repo.participant_counts(session, [event.id])
    registered_count, participated_count = counts.get(event.id, (0, 0))
    return ApiResponse(
        message="Event retrieved successfully",
        data=service.event_read(
            event,
            registered_count=registered_count,
            participated_count=participated_count,
        ),
    )


@router.get(
    "/{event_id}/report",
    response_model=ApiResponse[EventReportRead | None],
)
async def get_event_report(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventReportRead | None]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event report retrieved successfully",
        data=await service.read_event_report(session, event_id, actor.id),
    )


@router.put(
    "/{event_id}/report",
    response_model=ApiResponse[EventReportRead],
)
async def save_event_report(
    event_id: uuid.UUID,
    data: EventReportInput,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventReportRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event report submitted successfully",
        data=await service.save_event_report(session, event_id, data, actor.id),
    )


@router.get(
    "/{event_id}/report/attachments/{file_id}/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_event_report_attachment_download_url(
    event_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    user: User = Depends(require_permission("events.read")),
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[DownloadResponse]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    report = await repo.get_event_report(session, event_id)
    if (
        event is None
        or report is None
        or not any(
            link.file_id == file_id and link.file.deleted_at is None
            for link in report.attachments
        )
    ):
        raise HTTPException(404, "Event report attachment not found")
    is_admin, can_review = await service.event_visibility_context(session, user.id)
    service.require_event_visible(
        event, user.id, is_admin=is_admin, can_review=can_review
    )

    async def is_event_report_attachment(file: File) -> bool:
        return file.id == file_id and file.deleted_at is None

    return ApiResponse(
        message="Event report attachment download URL created successfully",
        data=await files.create_domain_download_url(
            file_id, actor=actor, authorize=is_event_report_attachment
        ),
    )
    counts = await repo.participant_counts(session, [event.id])
    registered_count, participated_count = counts.get(event.id, (0, 0))
    return ApiResponse(
        message="Event retrieved successfully",
        data=service.event_read(
            event,
            registered_count=registered_count,
            participated_count=participated_count,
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
    event = await repo.get_event(session, event_id)
    if event is None or not any(
        link.file_id == file_id and link.file.deleted_at is None
        for link in event.file_links
    ):
        raise HTTPException(404, "Event attachment not found")
    from app.modules.onboarding.services.common import active_roles
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(session, user.id)
    is_admin, can_review = await service.event_visibility_context(session, user.id)
    can_manage = "events.read" in permissions and (
        is_admin
        or event.created_by_user_id == user.id
        or (can_review and event.status == "PENDING_APPROVAL")
    )
    if not can_manage:
        if (
            "activities.read" not in permissions
            or "VOLUNTEER" not in await active_roles(session, user.id)
        ):
            raise HTTPException(404, "Event attachment not found")
        service.require_volunteer_event_visible(event)

    async def is_event_attachment(file: File) -> bool:
        return file.id == file_id and file.deleted_at is None

    return ApiResponse(
        message="Event attachment download URL created successfully",
        data=await files.create_domain_download_url(
            file_id, actor=actor, authorize=is_event_attachment
        ),
    )


@router.get("/{event_id}/attendance-qr", response_model=ApiResponse[EventAttendanceQrs])
async def get_event_attendance_qrs(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventAttendanceQrs]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    service.require_event_visible(
        event, actor.id, is_admin=is_admin, can_review=can_review
    )
    return ApiResponse(
        message="Event attendance QR codes retrieved successfully",
        data=await service.get_attendance_qrs(session, event_id),
    )


@router.post("/attendance/scan", response_model=ApiResponse[EventAttendanceScanRead])
async def scan_event_attendance(
    data: EventAttendanceScanInput,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventAttendanceScanRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    return ApiResponse(
        message="Event attendance recorded successfully",
        data=await service.scan_event_attendance(session, data, actor.id),
    )


@router.get(
    "/{event_id}/certificate/me",
    response_model=ApiResponse[EventCertificateRead],
)
async def my_event_certificate(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventCertificateRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.onboarding.services.common import active_roles

    if "VOLUNTEER" not in await active_roles(session, actor.id):
        raise HTTPException(403, "An active volunteer role is required")
    return ApiResponse(
        message="Event participation certificate retrieved successfully",
        data=await service.my_event_certificate(session, event_id, actor.id),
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
    event = await service.update_draft(session, event_id, data, actor.id)
    return ApiResponse(
        message=(
            "Rejected event changes saved successfully"
            if event.status == "REJECTED"
            else "Event draft updated successfully"
        ),
        data=event,
    )


@router.post("/{event_id}/publish", response_model=ApiResponse[EventRead])
async def publish_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.publish")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await service.publish_event(session, event_id, actor.id)
    message = (
        "Event submitted for approval"
        if event.status == "PENDING_APPROVAL"
        else "Event published successfully"
    )
    return ApiResponse(message=message, data=event)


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
        data=await service.review_event(session, event_id, data, actor.id),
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
        data=await service.cancel_event(session, event_id, data, actor.id),
    )


@router.post("/{event_id}/complete", response_model=ApiResponse[EventRead])
async def complete_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event marked as completed successfully",
        data=await service.complete_event(session, event_id, actor.id),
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
        message="Event archived successfully",
        data=await service.archive_event(session, event_id, actor.id),
    )


@router.delete("/{event_id}", response_model=ApiResponse[None])
async def delete_event_draft(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await service.delete_draft(session, event_id, actor.id)
    return ApiResponse(message="Event draft deleted successfully", data=None)
