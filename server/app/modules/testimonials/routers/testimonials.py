import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import AwareDatetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.testimonials import repositories as repo
from app.modules.testimonials.schemas import (
    PublicTestimonialRead,
    StaffTestimonialCreate,
    TestimonialCreate,
    TestimonialRead,
    TestimonialStatus,
    TestimonialSummary,
)
from app.modules.testimonials.services import testimonials as service
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1", tags=["testimonials"])


def require_permission(actor: WorkflowActor, permission: str) -> None:
    if permission not in actor.permissions:
        raise HTTPException(403, f"Insufficient permissions: requires {permission}")


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


@router.get(
    "/public/testimonials", response_model=PaginatedApiResponse[PublicTestimonialRead]
)
async def list_public_testimonials(
    response: Response,
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    # Publication changes must be visible without a cached public response.
    private(response)
    rows, meta = await repo.list_public(db, pagination)
    return PaginatedApiResponse(
        data=[service.public_read(row) for row in rows],
        meta=meta,
        message="Published testimonials retrieved",
    )


@router.get("/testimonials", response_model=PaginatedApiResponse[TestimonialSummary])
async def list_my_testimonials(
    response: Response,
    search: str | None = Query(default=None, max_length=200),
    status: TestimonialStatus | None = None,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.read_own")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    require_permission(actor, "testimonials.read_own")
    private(response)
    rows, meta = await repo.list_own(
        db,
        pagination,
        submitter_user_id=actor.user_id,
        search=search,
        status=status.value if status else None,
    )
    return PaginatedApiResponse(
        data=[service.summary(row) for row in rows],
        meta=meta,
        message="Testimonials retrieved",
    )


@router.post(
    "/testimonials", status_code=201, response_model=ApiResponse[TestimonialRead]
)
async def create_testimonial(
    data: TestimonialCreate,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.create_own")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    row = await service.create(db, actor, data)
    return ApiResponse(data=service.read(row), message="Testimonial submitted")


@router.get(
    "/testimonials/{testimonial_id}", response_model=ApiResponse[TestimonialRead]
)
async def get_my_testimonial(
    testimonial_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.read_own")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(
        data=service.read(await service.retrieve_own(db, actor, testimonial_id))
    )


@router.post(
    "/testimonials/{testimonial_id}/withdraw",
    response_model=ApiResponse[TestimonialRead],
)
async def withdraw_my_testimonial(
    testimonial_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(
        require_actor_permission("testimonials.withdraw_own")
    ),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    row = await service.withdraw(db, actor, testimonial_id)
    return ApiResponse(data=service.read(row), message="Testimonial withdrawn")


@router.delete("/testimonials/{testimonial_id}", status_code=204)
async def delete_my_testimonial(
    testimonial_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.delete_own")),
    db: AsyncSession = Depends(get_db),
):
    await service.remove(db, actor, testimonial_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.get(
    "/admin/testimonials", response_model=PaginatedApiResponse[TestimonialSummary]
)
async def list_admin_testimonials(
    response: Response,
    search: str | None = Query(default=None, max_length=200),
    status: TestimonialStatus | None = None,
    user_type: Literal[
        "VOLUNTEER", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR", "ADDED"
    ]
    | None = None,
    sort_order: Literal["asc", "desc"] = "desc",
    submitted_from: AwareDatetime | None = None,
    submitted_to: AwareDatetime | None = None,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.read_all")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    require_permission(actor, "testimonials.read_all")
    private(response)
    if submitted_from and submitted_to and submitted_from > submitted_to:
        raise HTTPException(422, "Submitted from must be on or before submitted to")
    rows, meta = await repo.list_admin(
        db,
        pagination,
        search=search,
        status=status.value if status else None,
        user_type=user_type,
        sort_order=sort_order,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
    )
    return PaginatedApiResponse(
        data=[service.summary(row) for row in rows],
        meta=meta,
        message="Testimonials retrieved",
    )


@router.get("/admin/testimonials/summary", response_model=ApiResponse[dict[str, int]])
async def admin_testimonial_summary(
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.read_all")),
    db: AsyncSession = Depends(get_db),
):
    require_permission(actor, "testimonials.read_all")
    private(response)
    return ApiResponse(data=await repo.admin_counts(db))


@router.post(
    "/admin/testimonials", status_code=201, response_model=ApiResponse[TestimonialRead]
)
async def add_testimonial(
    data: StaffTestimonialCreate,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.create")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    row = await service.create_on_behalf(db, actor, data)
    return ApiResponse(
        data=service.read(row),
        message="Testimonial published" if data.publish else "Testimonial added",
    )


@router.get(
    "/admin/testimonials/{testimonial_id}",
    response_model=ApiResponse[TestimonialRead],
)
async def get_admin_testimonial(
    testimonial_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.read_all")),
    db: AsyncSession = Depends(get_db),
):
    require_permission(actor, "testimonials.read_all")
    private(response)
    return ApiResponse(data=service.read(await service.retrieve(db, testimonial_id)))


@router.post(
    "/admin/testimonials/{testimonial_id}/publish",
    response_model=ApiResponse[TestimonialRead],
)
async def publish_testimonial(
    testimonial_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.publish")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    row = await service.change_status(
        db, actor, testimonial_id, TestimonialStatus.PUBLISHED
    )
    return ApiResponse(data=service.read(row), message="Testimonial published")


@router.post(
    "/admin/testimonials/{testimonial_id}/reject",
    response_model=ApiResponse[TestimonialRead],
)
async def reject_testimonial(
    testimonial_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.reject")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    row = await service.change_status(
        db, actor, testimonial_id, TestimonialStatus.REJECTED
    )
    return ApiResponse(data=service.read(row), message="Testimonial rejected")


@router.post(
    "/admin/testimonials/{testimonial_id}/unpublish",
    response_model=ApiResponse[TestimonialRead],
)
async def unpublish_testimonial(
    testimonial_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("testimonials.unpublish")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    row = await service.change_status(
        db, actor, testimonial_id, TestimonialStatus.UNPUBLISHED
    )
    return ApiResponse(data=service.read(row), message="Testimonial unpublished")
