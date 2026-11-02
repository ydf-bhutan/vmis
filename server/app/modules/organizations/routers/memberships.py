import uuid
from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.coordinators.services.scope import organization_scope
from app.modules.onboarding.documentation import operation_description
from app.modules.onboarding.services.common import (
    WorkflowActor,
    get_actor,
    require_actor_permission,
)
from app.modules.organizations.models import OrganizationMembership as Membership
from app.modules.organizations.schemas import MembershipCreate, MembershipResponse
from app.modules.organizations.services import memberships as service
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
    pagination_params,
)
from app.shared.workflow_schemas import RequiredReview

router = APIRouter(prefix="/api/v1", tags=["organization memberships"])


@router.get(
    "/me/organization-memberships",
    response_model=PaginatedApiResponse[MembershipResponse],
    summary="GET me/organization-memberships",
    description=operation_description("/api/v1/me/organization-memberships", "GET"),
)
async def own(
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    rows, meta = await paginate_statement(
        db,
        select(Membership)
        .where(Membership.user_id == actor.user_id)
        .order_by(Membership.created_at.desc(), Membership.id),
        pagination,
    )
    return {"data": rows, "meta": meta}


@router.post(
    "/me/organization-memberships",
    status_code=201,
    response_model=ApiResponse[MembershipResponse],
    summary="POST me/organization-memberships",
    description=operation_description("/api/v1/me/organization-memberships", "POST"),
)
async def submit(
    data: MembershipCreate,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.create_own")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {"data": await service.submit(db, actor, settings, data)}


@router.post(
    "/me/organization-memberships/{membership_id}/make-primary",
    response_model=ApiResponse[MembershipResponse],
    summary="POST me/organization-memberships/{membership_id}/make-primary",
    description=operation_description(
        "/api/v1/me/organization-memberships/{membership_id}/make-primary", "POST"
    ),
)
async def primary(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.owner_action(db, actor, membership_id, True)}


@router.post(
    "/me/organization-memberships/{membership_id}/leave",
    response_model=ApiResponse[MembershipResponse],
    summary="POST me/organization-memberships/{membership_id}/leave",
    description=operation_description(
        "/api/v1/me/organization-memberships/{membership_id}/leave", "POST"
    ),
)
async def leave(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.owner_action(db, actor, membership_id, False)}


@router.get(
    "/coordinator/organization-memberships/pending",
    response_model=PaginatedApiResponse[MembershipResponse],
    summary="GET coordinator/organization-memberships/pending",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships/pending", "GET"
    ),
)
@router.get(
    "/coordinator/organization-memberships",
    response_model=PaginatedApiResponse[MembershipResponse],
    summary="GET coordinator/organization-memberships",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships", "GET"
    ),
)
async def scoped(
    organization_id: uuid.UUID | None = None,
    status: Literal["PENDING", "ACTIVE", "INACTIVE", "LEFT", "REMOVED"] = "PENDING",
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("organizations.memberships.read_scoped")
    stmt = select(Membership).where(Membership.status == status)
    if "organizations.memberships.manage" not in actor.permissions:
        stmt = stmt.where(
            Membership.organization_id.in_(organization_scope(actor.user_id))
        )
    if organization_id:
        stmt = stmt.where(Membership.organization_id == organization_id)
    rows, meta = await paginate_statement(
        db, stmt.order_by(Membership.created_at, Membership.id), pagination
    )
    return {"data": rows, "meta": meta}


@router.post(
    "/coordinator/organization-memberships/{membership_id}/approve",
    response_model=ApiResponse[MembershipResponse],
    summary="POST coordinator/organization-memberships/{membership_id}/approve",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships/{membership_id}/approve", "POST"
    ),
)
async def approve(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.review(db, actor, membership_id, True, None)}


@router.post(
    "/coordinator/organization-memberships/{membership_id}/reject",
    response_model=ApiResponse[MembershipResponse],
    summary="POST coordinator/organization-memberships/{membership_id}/reject",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships/{membership_id}/reject", "POST"
    ),
)
async def reject(
    membership_id: uuid.UUID,
    data: RequiredReview,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.review(db, actor, membership_id, False, data.comment)}
