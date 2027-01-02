import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.feedback.repositories import feedback as repo
from app.modules.feedback.schemas.feedback import (
    FeedbackAnalytics,
    FeedbackFormRead,
    FeedbackSettingsRead,
    FeedbackSettingsSave,
    FeedbackSubmissionCreate,
    FeedbackSubmissionRead,
    FeedbackSubmissionSummary,
    QualitativeAnswerRead,
)
from app.modules.feedback.services import analytics as analytics_service
from app.modules.feedback.services import exports as exports_service
from app.modules.feedback.services import forms as forms_service
from app.modules.feedback.services import submission_views as submission_views_service
from app.modules.feedback.services import submissions as submissions_service
from app.modules.onboarding.services.common import (
    WorkflowActor,
    get_actor,
    require_actor_permission,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1", tags=["feedback"])
MAX_EXPORT_SUBMISSIONS = 1_000


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


@router.get("/feedback/form", response_model=ApiResponse[FeedbackFormRead])
async def get_feedback_form(
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    submissions_service.submitter_role(actor)
    return ApiResponse(data=await forms_service.current_form(db, actor.user_id))


@router.post(
    "/feedback/submissions",
    status_code=201,
    response_model=ApiResponse[FeedbackSubmissionRead],
)
async def submit_feedback(
    data: FeedbackSubmissionCreate,
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(
        data=submission_views_service.detail(
            await submissions_service.submit(db, actor, data)
        ),
        message="Feedback submitted",
    )


@router.get(
    "/feedback/submissions/me",
    response_model=PaginatedApiResponse[FeedbackSubmissionSummary],
)
async def list_my_feedback_submissions(
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    private(response)
    rows, meta = await repo.list_user_submissions(db, pagination, actor.user_id)
    return PaginatedApiResponse(
        data=[submission_views_service.summary(row) for row in rows],
        meta=meta,
        message="Your feedback submissions were retrieved",
    )


@router.get(
    "/feedback/submissions/me/{submission_id}",
    response_model=ApiResponse[FeedbackSubmissionRead],
)
async def get_my_feedback_submission(
    submission_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    row = await repo.get_user_submission(db, actor.user_id, submission_id)
    if row is None:
        raise HTTPException(404, "Feedback submission not found")
    return ApiResponse(data=submission_views_service.detail(row))


@router.delete("/feedback/submissions/me/{submission_id}", status_code=204)
async def delete_my_feedback_submission(
    submission_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("feedback.delete_own")),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await submissions_service.delete_submission(
        db, actor, submission_id, owner_only=True
    )
    return Response(status_code=204)


@router.get(
    "/admin/feedback/submissions",
    response_model=PaginatedApiResponse[FeedbackSubmissionSummary],
)
async def list_feedback_submissions(
    response: Response,
    search: str | None = Query(default=None, max_length=200),
    role_code: Literal[
        "AUTHENTICATED_USER",
        "VOLUNTEER",
        "CLUSTER_COORDINATOR",
        "DZONGKHAG_COORDINATOR",
    ]
    | None = None,
    submitted_from: datetime | None = None,
    submitted_to: datetime | None = None,
    sort_by: Literal["submitted_at", "user_name", "overall_rating"] = "submitted_at",
    sort_order: Literal["asc", "desc"] = "desc",
    actor: WorkflowActor = Depends(require_actor_permission("feedback.view")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    del actor
    private(response)
    rows, meta = await repo.list_submissions(
        db,
        pagination,
        search=search,
        role_code=role_code,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedApiResponse(
        data=[submission_views_service.summary(row) for row in rows],
        meta=meta,
        message="Feedback submissions retrieved",
    )


@router.get(
    "/admin/feedback/submissions/{submission_id}",
    response_model=ApiResponse[FeedbackSubmissionRead],
)
async def get_feedback_submission(
    submission_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("feedback.view")),
    db: AsyncSession = Depends(get_db),
):
    del actor
    private(response)
    row = await repo.get_submission(db, submission_id)
    if row is None:
        raise HTTPException(404, "Feedback submission not found")
    return ApiResponse(data=submission_views_service.detail(row))


@router.delete("/admin/feedback/submissions/{submission_id}", status_code=204)
async def delete_feedback_submission(
    submission_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("feedback.delete")),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await submissions_service.delete_submission(
        db, actor, submission_id, owner_only=False
    )
    return Response(status_code=204)


@router.get("/admin/feedback/analytics", response_model=ApiResponse[FeedbackAnalytics])
async def get_feedback_analytics(
    response: Response,
    submitted_from: datetime | None = None,
    submitted_to: datetime | None = None,
    question_search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["position", "responses"] = "position",
    role_code: Literal[
        "AUTHENTICATED_USER",
        "VOLUNTEER",
        "CLUSTER_COORDINATOR",
        "DZONGKHAG_COORDINATOR",
    ]
    | None = None,
    actor: WorkflowActor = Depends(require_actor_permission("feedback.view")),
    db: AsyncSession = Depends(get_db),
):
    del actor
    private(response)
    return ApiResponse(
        data=await analytics_service.analytics(
            db,
            submitted_from=submitted_from,
            submitted_to=submitted_to,
            question_search=question_search,
            sort_order=sort_order,
            role_code=role_code,
        )
    )


@router.get(
    "/admin/feedback/qualitative",
    response_model=PaginatedApiResponse[QualitativeAnswerRead],
)
async def list_qualitative_feedback(
    response: Response,
    search: str | None = Query(default=None, max_length=200),
    role_code: Literal[
        "AUTHENTICATED_USER",
        "VOLUNTEER",
        "CLUSTER_COORDINATOR",
        "DZONGKHAG_COORDINATOR",
    ]
    | None = None,
    question_key: uuid.UUID | None = None,
    submitted_from: datetime | None = None,
    submitted_to: datetime | None = None,
    sort_order: Literal["asc", "desc"] = "desc",
    actor: WorkflowActor = Depends(require_actor_permission("feedback.view")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    del actor
    private(response)
    rows, meta = await repo.list_qualitative(
        db,
        pagination,
        search=search,
        role_code=role_code,
        question_key=question_key,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
        sort_order=sort_order,
    )
    return PaginatedApiResponse(
        data=[analytics_service.qualitative_read(row) for row in rows],
        meta=meta,
        message="Written feedback retrieved",
    )


@router.get("/admin/feedback/export")
async def export_feedback(
    format: Literal["csv", "xlsx"] = "csv",
    view: Literal["summary", "question", "individual"] = "individual",
    search: str | None = Query(default=None, max_length=200),
    role_code: Literal[
        "AUTHENTICATED_USER",
        "VOLUNTEER",
        "CLUSTER_COORDINATOR",
        "DZONGKHAG_COORDINATOR",
    ]
    | None = None,
    submitted_from: datetime | None = None,
    submitted_to: datetime | None = None,
    actor: WorkflowActor = Depends(require_actor_permission("feedback.export")),
    db: AsyncSession = Depends(get_db),
):
    rows = await repo.all_filtered_submissions(
        db,
        limit=MAX_EXPORT_SUBMISSIONS + 1,
        search=search if view == "individual" else None,
        role_code=role_code,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
    )
    if len(rows) > MAX_EXPORT_SUBMISSIONS:
        raise HTTPException(
            413, "Export up to 1,000 submissions at a time. Narrow the date range."
        )
    headers, export_rows = exports_service.export_table(rows, view, search=search)
    if format == "xlsx":
        content = await run_in_threadpool(
            exports_service.tabular_xlsx, headers, export_rows, sheet_name=view.title()
        )
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content = await run_in_threadpool(
            exports_service.tabular_csv, headers, export_rows
        )
        media_type = "text/csv; charset=utf-8"
    await record_access(
        db,
        actor.user_id,
        "FEEDBACK_EXPORTED",
        "feedback_export",
        uuid.UUID(int=1),
        {"count": len(rows), "format": format, "type": view},
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": (
                f'attachment; filename="vmis-feedback-{view}.{format}"'
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/admin/feedback/settings", response_model=ApiResponse[FeedbackSettingsRead]
)
async def get_feedback_settings(
    response: Response,
    actor: WorkflowActor = Depends(
        require_actor_permission("feedback.settings.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    del actor
    private(response)
    return ApiResponse(data=await forms_service.settings(db))


@router.put(
    "/admin/feedback/settings", response_model=ApiResponse[FeedbackSettingsRead]
)
async def update_feedback_settings(
    data: FeedbackSettingsSave,
    response: Response,
    actor: WorkflowActor = Depends(
        require_actor_permission("feedback.settings.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(
        data=await forms_service.save_settings(db, actor, data),
        message="Feedback settings saved as a draft",
    )


@router.post(
    "/admin/feedback/settings/publish",
    response_model=ApiResponse[FeedbackSettingsRead],
)
async def publish_feedback_settings(
    response: Response,
    expected_version: int = Query(ge=1),
    actor: WorkflowActor = Depends(
        require_actor_permission("feedback.settings.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(
        data=await forms_service.publish_settings(db, actor, expected_version),
        message="Feedback form published",
    )
