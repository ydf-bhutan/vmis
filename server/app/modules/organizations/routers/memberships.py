import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.services.scope import (
    area_scope,
    managed_membership_scope,
    membership_scope,
    organization_scope,
)
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.documentation import operation_description
from app.modules.onboarding.services.common import (
    WorkflowActor,
    get_actor,
    require_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.organizations.models import Organization
from app.modules.organizations.models import OrganizationMembership as Membership
from app.modules.organizations.schemas import (
    MembershipCreate,
    MembershipResponse,
    OwnMembershipResponse,
)
from app.modules.organizations.schemas.membership_review import (
    MembershipDecision,
    MembershipReason,
    MembershipReviewDetail,
    MembershipSummary,
    MembershipVersion,
    OwnCoordinatorArea,
    OwnerMembershipDetail,
    OwnOrganizationEntry,
)
from app.modules.organizations.services import membership_views
from app.modules.organizations.services import memberships as service
from app.modules.users.models import User, UserProfile
from app.modules.users.services.avatars import avatar_download
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
    pagination_params,
)

router = APIRouter(prefix="/api/v1", tags=["organization memberships"])


@router.get(
    "/me/coordinator-areas", response_model=PaginatedApiResponse[OwnCoordinatorArea]
)
async def own_coordinator_areas(
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    from app.modules.locations.models import Location

    actor.require("profile.read")
    rows, meta = await paginate_statement(
        db,
        select(Location)
        .where(Location.id.in_(area_scope(actor.user_id)), Location.is_active.is_(True))
        .order_by(Location.name, Location.id),
        pagination,
    )
    return {"data": [{"id": row.id, "name": row.name} for row in rows], "meta": meta}


@router.get(
    "/me/organizations", response_model=PaginatedApiResponse[OwnOrganizationEntry]
)
async def own_organizations(
    search: str | None = Query(None, max_length=255),
    status: str | None = Query(None, max_length=20),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("profile.read")
    current = ["PENDING", "REVISION_REQUIRED", "REJECTED", "ACTIVE"]
    membership_id = (
        select(Membership.id)
        .where(
            Membership.user_id == actor.user_id,
            Membership.organization_id == Organization.id,
            Membership.status.in_(current),
        )
        .order_by(
            (Membership.status == "ACTIVE").desc(),
            Membership.created_at.desc(),
            Membership.id,
        )
        .limit(1)
        .correlate(Organization)
        .scalar_subquery()
    )
    coordinated = Organization.id.in_(organization_scope(actor.user_id))
    statement = select(Organization).where(or_(membership_id.is_not(None), coordinated))
    if search and search.strip():
        term = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        statement = statement.where(
            or_(
                Organization.name.ilike(f"%{term}%", escape="\\"),
                Organization.acronym.ilike(f"%{term}%", escape="\\"),
            )
        )
    if status:
        statement = statement.where(
            select(Membership.id)
            .where(
                Membership.user_id == actor.user_id,
                Membership.organization_id == Organization.id,
                Membership.id == membership_id,
                Membership.status == status,
            )
            .exists()
        )
    rows, meta = await paginate_statement(
        db, statement.order_by(Organization.name, Organization.id), pagination
    )
    ids = [row.id for row in rows]
    memberships = (
        (
            await db.scalars(
                select(Membership)
                .where(
                    Membership.user_id == actor.user_id,
                    Membership.organization_id.in_(ids),
                    Membership.status.in_(current),
                )
                .order_by(
                    (Membership.status == "ACTIVE").desc(),
                    Membership.created_at.desc(),
                    Membership.id,
                )
            )
        ).all()
        if ids
        else []
    )
    by_org = {}
    for membership in memberships:
        by_org.setdefault(membership.organization_id, membership)
    coordinated_ids = (
        set(
            (
                await db.scalars(
                    organization_scope(actor.user_id).where(Organization.id.in_(ids))
                )
            ).all()
        )
        if ids
        else set()
    )
    may_read = bool(
        {"organizations.read", "organizations.read_scoped"} & actor.permissions
    )
    return {
        "data": [
            {
                "organization_id": row.id,
                "organization_name": row.name,
                "logo_file_id": row.logo_file_id,
                "membership": OwnMembershipResponse.model_validate(
                    {
                        **MembershipResponse.model_validate(
                            by_org[row.id]
                        ).model_dump(),
                        "organization_name": row.name,
                    }
                )
                if row.id in by_org
                else None,
                "coordinator": row.id in coordinated_ids,
                "can_manage": may_read and row.id in coordinated_ids,
            }
            for row in rows
        ],
        "meta": meta,
    }


@router.get(
    "/me/organization-memberships",
    response_model=PaginatedApiResponse[OwnMembershipResponse],
    summary="GET me/organization-memberships",
    description=operation_description("/api/v1/me/organization-memberships", "GET"),
)
async def own(
    current: bool | None = None,
    status: Literal[
        "PENDING",
        "REVISION_REQUIRED",
        "REJECTED",
        "ACTIVE",
        "INACTIVE",
        "LEFT",
        "REMOVED",
    ]
    | None = None,
    search: str | None = Query(None, max_length=255),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("profile.read")
    statement = select(Membership).where(Membership.user_id == actor.user_id)
    if current is not None:
        predicate = Membership.status.in_(
            ["PENDING", "REVISION_REQUIRED", "REJECTED", "ACTIVE"]
        )
        statement = statement.where(predicate if current else ~predicate)
    if status is not None:
        statement = statement.where(Membership.status == status)
    if search and search.strip():
        term = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{term}%"
        statement = statement.join(
            Organization, Organization.id == Membership.organization_id
        ).where(
            or_(
                Organization.name.ilike(pattern, escape="\\"),
                Organization.acronym.ilike(pattern, escape="\\"),
            )
        )
    rows, meta = await paginate_statement(
        db,
        statement.order_by(
            (Membership.status == "ACTIVE").desc(),
            Membership.is_primary.desc(),
            Membership.created_at.desc(),
            Membership.id,
        ),
        pagination,
    )
    names = {
        identifier: name
        for identifier, name in (
            await db.execute(
                select(Organization.id, Organization.name).where(
                    Organization.id.in_([row.organization_id for row in rows])
                )
            )
        ).all()
    }
    return {
        "data": [
            OwnMembershipResponse.model_validate(
                {
                    **MembershipResponse.model_validate(row).model_dump(),
                    "organization_name": names[row.organization_id],
                }
            )
            for row in rows
        ],
        "meta": meta,
    }


@router.post(
    "/me/organization-memberships",
    status_code=201,
    response_model=ApiResponse[MembershipResponse],
    summary="POST me/organization-memberships",
    description=operation_description("/api/v1/me/organization-memberships", "POST"),
)
async def submit(
    data: MembershipCreate,
    actor: WorkflowActor = Depends(get_actor),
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
    response_model=PaginatedApiResponse[MembershipSummary],
    summary="GET coordinator/organization-memberships/pending",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships/pending", "GET"
    ),
)
@router.get(
    "/coordinator/organization-memberships",
    response_model=PaginatedApiResponse[MembershipSummary],
    summary="GET coordinator/organization-memberships",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships", "GET"
    ),
)
async def scoped(
    organization_id: uuid.UUID | None = None,
    search: str | None = Query(None, max_length=150),
    status: Literal[
        "PENDING",
        "REVISION_REQUIRED",
        "REJECTED",
        "ACTIVE",
        "INACTIVE",
        "LEFT",
        "REMOVED",
    ] = "PENDING",
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("organizations.memberships.read_scoped")
    stmt = select(Membership).where(
        Membership.status == status,
        managed_membership_scope(actor)
        if status in {"ACTIVE", "INACTIVE", "LEFT", "REMOVED"}
        else membership_scope(actor, settings),
    )
    if organization_id:
        stmt = stmt.where(Membership.organization_id == organization_id)
    if search and search.strip():
        term = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{term}%"
        stmt = stmt.where(
            select(User.id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(
                User.id == Membership.user_id,
                User.deleted_at.is_(None),
                or_(
                    User.username.ilike(pattern, escape="\\"),
                    User.email.ilike(pattern, escape="\\"),
                    func.concat_ws(
                        " ",
                        UserProfile.first_name,
                        UserProfile.middle_name,
                        UserProfile.last_name,
                    ).ilike(pattern, escape="\\"),
                ),
            )
            .exists()
        )
    rows, meta = await paginate_statement(
        db,
        stmt.order_by(Membership.created_at.desc(), Membership.id.desc()),
        pagination,
    )
    return {"data": await membership_views.summaries(db, rows), "meta": meta}


@router.post(
    "/coordinator/organization-memberships/{membership_id}/remove",
    response_model=ApiResponse[MembershipResponse],
)
async def remove_member(
    membership_id: uuid.UUID,
    data: MembershipReason,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await service.remove_member(
            db, actor, membership_id, data.comment, data.version
        )
    }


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
    data: MembershipDecision,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.review(
            db, actor, settings, membership_id, "ACTIVE", data.comment, data.version
        )
    }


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
    data: MembershipReason,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.review(
            db, actor, settings, membership_id, "REJECTED", data.comment, data.version
        )
    }


@router.get(
    "/coordinator/organization-memberships/{membership_id}",
    response_model=ApiResponse[MembershipReviewDetail],
)
async def review_detail(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await membership_views.reviewer_detail(
            db, actor, settings, membership_id
        )
    }


@router.get(
    "/me/organization-memberships/{membership_id}",
    response_model=ApiResponse[OwnerMembershipDetail],
)
async def own_detail(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("profile.read")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await membership_views.owner_detail(db, actor, membership_id)}


@router.post(
    "/coordinator/organization-memberships/{membership_id}/request-revision",
    response_model=ApiResponse[MembershipResponse],
)
async def request_revision(
    membership_id: uuid.UUID,
    data: MembershipReason,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.review(
            db,
            actor,
            settings,
            membership_id,
            "REVISION_REQUIRED",
            data.comment,
            data.version,
        )
    }


@router.post(
    "/me/organization-memberships/{membership_id}/resubmit",
    response_model=ApiResponse[MembershipResponse],
)
async def resubmit(
    membership_id: uuid.UUID,
    data: MembershipVersion,
    actor: WorkflowActor = Depends(require_actor_permission("profile.update")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.resubmit(db, actor, membership_id, data.version)}


@router.get(
    "/coordinator/organization-memberships/{membership_id}/avatar-url",
    response_model=ApiResponse[DownloadResponse | None],
)
async def review_avatar(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    files: FileService = Depends(get_file_service),
):
    row = await membership_views.reviewer_record(db, actor, settings, membership_id)
    return {
        "data": await avatar_download(files, actor, user_id=row.user_id)
        if row.user_id
        else None
    }
