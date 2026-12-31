import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.events.routers.common import event_export_content_disposition
from app.modules.events.schemas import (
    EventFeedbackInput,
    EventFeedbackQuestionsInput,
    EventFeedbackRead,
    EventFeedbackSummary,
    EventMyFeedbackRead,
    EventRead,
)
from app.modules.events.schemas.feedback import EventFeedbackAnswerRead
from app.modules.events.services import event_feedback as event_feedback_service
from app.modules.events.services import (
    event_feedback_exports as event_feedback_exports_service,
)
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
    data, meta = await event_feedback_service.list_my_event_feedback(
        session, actor.id, pagination
    )
    return PaginatedApiResponse(
        message="Your completed event feedback retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get(
    "/{event_id}/feedback/summary",
    response_model=ApiResponse[EventFeedbackSummary],
)
async def event_feedback_summary(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventFeedbackSummary]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event feedback summary retrieved successfully",
        data=await event_feedback_service.summarize_event_feedback(
            session, event_id, actor.id
        ),
    )


@router.get(
    "/{event_id}/feedback/answers",
    response_model=PaginatedApiResponse[EventFeedbackAnswerRead],
)
async def event_feedback_answers(
    event_id: uuid.UUID,
    response: Response,
    question_id: uuid.UUID,
    search: str | None = Query(default=None, max_length=255),
    sort_by: Literal["newest", "oldest"] = "newest",
    pagination: PaginationParams = Depends(pagination_params),
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    rows, meta = await event_feedback_service.list_event_feedback_answers(
        session,
        event_id,
        actor.id,
        pagination,
        question_id=question_id,
        search=search,
        sort_by=sort_by,
    )
    return {"data": rows, "meta": meta}


@router.get("/{event_id}/feedback/export")
async def export_event_feedback(
    event_id: uuid.UUID,
    file_format: Literal["csv", "xlsx"] = Query(default="csv", alias="format"),
    view: Literal["summary", "question", "individual"] = "individual",
    question_id: uuid.UUID | None = None,
    search: str | None = Query(default=None, max_length=255),
    rating: int | None = Query(default=None, ge=1, le=10),
    has_comment: bool = False,
    sort_by: Literal["newest", "oldest", "lowest_rating", "highest_rating"] = "newest",
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    event_title, content = await event_feedback_exports_service.export_event_feedback(
        session,
        event_id,
        actor.id,
        file_format=file_format,
        view=view,
        question_id=question_id,
        search=search,
        rating=rating,
        has_comment=has_comment,
        sort_by=sort_by,
    )
    await record_access(
        session,
        actor.id,
        "EVENT_FEEDBACK_EXPORTED",
        "event",
        event_id,
        {"format": file_format, "type": view},
    )
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8"
        if file_format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": event_export_content_disposition(
                event_title,
                "Feedback responses" if view == "individual" else f"Feedback {view}",
                file_format,
            ),
        },
    )


@router.delete(
    "/{event_id}/feedback",
    response_model=ApiResponse[int],
)
async def delete_event_feedback(
    event_id: uuid.UUID,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[int]:
    deleted_count = await event_feedback_service.delete_event_feedback(
        session, event_id, actor.id
    )
    return ApiResponse(
        message="Event feedback responses deleted successfully", data=deleted_count
    )


@router.delete("/{event_id}/feedback/{feedback_id}", status_code=204)
async def delete_event_feedback_response(
    event_id: uuid.UUID,
    feedback_id: uuid.UUID,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> None:
    await event_feedback_service.delete_event_feedback_response(
        session, event_id, feedback_id, actor.id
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
    search: str | None = Query(default=None, max_length=255),
    rating: int | None = Query(default=None, ge=1, le=10),
    has_comment: bool = Query(default=False),
    sort_by: Literal["newest", "oldest", "lowest_rating", "highest_rating"] = Query(
        default="newest"
    ),
) -> PaginatedApiResponse[EventFeedbackRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await event_feedback_service.list_event_feedback(
        session,
        event_id,
        actor.id,
        pagination,
        search=search,
        rating=rating,
        has_comment=has_comment,
        sort_by=sort_by,
    )
    return PaginatedApiResponse(
        message="Event feedback retrieved successfully", data=data, meta=meta
    )


@router.put(
    "/{event_id}/feedback-questions",
    response_model=ApiResponse[EventRead],
)
async def update_event_feedback_questions(
    event_id: uuid.UUID,
    data: EventFeedbackQuestionsInput,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event feedback questions updated successfully",
        data=await event_feedback_service.update_feedback_questions(
            session, event_id, data, actor.id
        ),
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
    return ApiResponse(
        message="Event feedback submitted successfully",
        data=await event_feedback_service.submit_event_feedback(
            session, event_id, data, actor.id
        ),
    )
