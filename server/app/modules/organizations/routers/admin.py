import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.coordinators.services.scope import (
    managed_organization_scope,
    require_managed_organization,
)
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    require_actor_permission,
    require_any_actor_permission,
)
from app.modules.organizations.models import Organization, OrganizationType
from app.modules.organizations.repositories import organizations as repo
from app.modules.organizations.schemas.organization import (
    OrganizationCreate,
    OrganizationOption,
    OrganizationResponse,
    OrganizationUpdate,
)
from app.modules.organizations.schemas.organization_type import (
    OrganizationTypeCreate,
    OrganizationTypeResponse,
    OrganizationTypeUpdate,
)
from app.modules.organizations.services import organizations as service
from app.modules.users.services.related import with_related
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
    pagination_params,
)
from app.shared.api_documentation import operation_description
from app.shared.responses import paginate_mappings

router = APIRouter(prefix="/api/v1/admin", tags=["organizations (admin)"])


@router.get(
    "/organization-types",
    response_model=PaginatedApiResponse[OrganizationTypeResponse],
    summary="GET admin/organization-types",
    description=operation_description("/api/v1/admin/organization-types", "GET"),
)
async def types(
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.types.manage")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("organizations.types.manage")
    rows, meta = await paginate_statement(
        db,
        select(OrganizationType).order_by(OrganizationType.name, OrganizationType.id),
        pagination,
    )
    return {"data": rows, "meta": meta}


@router.post(
    "/organization-types",
    status_code=201,
    response_model=ApiResponse[OrganizationTypeResponse],
    summary="POST admin/organization-types",
    description=operation_description("/api/v1/admin/organization-types", "POST"),
)
async def create_type(
    data: OrganizationTypeCreate,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.types.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.create_type(db, actor, data)}


@router.patch(
    "/organization-types/{type_id}",
    response_model=ApiResponse[OrganizationTypeResponse],
    summary="PATCH admin/organization-types/{type_id}",
    description=operation_description(
        "/api/v1/admin/organization-types/{type_id}", "PATCH"
    ),
)
async def update_type(
    type_id: uuid.UUID,
    data: OrganizationTypeUpdate,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.types.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.update_type(db, actor, type_id, data)}


@router.delete(
    "/organization-types/{type_id}",
    response_model=ApiResponse[None],
    summary="Delete an unused organization type",
    description="Requires organizations.types.delete. Referenced types cannot be deleted; the database preserves organization and proposal history.",
)
async def delete_type(
    type_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.types.delete")
    ),
    db: AsyncSession = Depends(get_db),
):
    await service.delete_type(db, actor, type_id)
    return {"data": None, "message": "Organization type deleted successfully"}


@router.post(
    "/organization-types/{type_id}/activate",
    response_model=ApiResponse[OrganizationTypeResponse],
    summary="POST admin/organization-types/{type_id}/activate",
    description=operation_description(
        "/api/v1/admin/organization-types/{type_id}/activate", "POST"
    ),
)
async def activate_type(
    type_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.types.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.set_type_active(db, actor, type_id, True)}


@router.post(
    "/organization-types/{type_id}/deactivate",
    response_model=ApiResponse[OrganizationTypeResponse],
    summary="POST admin/organization-types/{type_id}/deactivate",
    description=operation_description(
        "/api/v1/admin/organization-types/{type_id}/deactivate", "POST"
    ),
)
async def deactivate_type(
    type_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.types.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.set_type_active(db, actor, type_id, False)}


# Any page with an Organization / Institution filter or choice can load its names.
# Names of active ones are already public; assigned-area pages list only their own.
OPTIONS_FOR_ALL = (
    "organizations.read",
    "organizations.memberships.manage",
    "organizations.requests.read_all",
    "volunteers.read_all",
    "volunteers.consents.read_all",
    "coordinators.applications.read_all",
    "coordinators.assignments.read",
    "coordinators.assignments.manage",
)
OPTIONS_FOR_ASSIGNED = (
    "organizations.read_scoped",
    "organizations.memberships.read_scoped",
    "organizations.requests.read_scoped",
    "volunteers.read_scoped",
    "volunteers.consents.read_scoped",
)


def _read_scope(actor: WorkflowActor):
    if "organizations.read" in actor.permissions:
        return None
    return managed_organization_scope(actor.user_id, read_only=True)


@router.get(
    "/organizations",
    response_model=PaginatedApiResponse[OrganizationResponse],
    summary="GET admin/organizations",
    description=operation_description("/api/v1/admin/organizations", "GET"),
)
async def organizations(
    search: str | None = Query(None, max_length=255),
    organization_type_id: uuid.UUID | None = None,
    organization_type_code: str | None = Query(None, max_length=50),
    location_id: uuid.UUID | None = None,
    status: Literal["ACTIVE", "SUSPENDED", "ARCHIVED"] | None = None,
    actor: WorkflowActor = Depends(
        require_any_actor_permission("organizations.read", "organizations.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    statement = repo.organization_statement(
        public=False,
        scope=_read_scope(actor),
        search=search,
        type_id=organization_type_id,
        type_code=organization_type_code,
        location_id=location_id,
        status=status,
    )
    rows, meta = await paginate_statement(db, statement, pagination)
    return {"data": rows, "meta": meta}


@router.get(
    "/organizations/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="Count organizations / institutions by status",
)
async def organization_summary(
    actor: WorkflowActor = Depends(
        require_any_actor_permission("organizations.read", "organizations.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await repo.organization_counts(db, _read_scope(actor))}


@router.post(
    "/organizations",
    status_code=201,
    response_model=ApiResponse[OrganizationResponse],
    summary="POST admin/organizations",
    description=operation_description("/api/v1/admin/organizations", "POST"),
)
async def create(
    data: OrganizationCreate,
    actor: WorkflowActor = Depends(require_actor_permission("organizations.create")),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {"data": await service.create(db, actor, data, files)}


@router.get(
    "/organizations/options",
    response_model=PaginatedApiResponse[OrganizationOption],
)
async def managed_organization_options(
    response: Response,
    search: str | None = Query(None, max_length=255),
    actor: WorkflowActor = Depends(
        require_any_actor_permission(*OPTIONS_FOR_ALL, *OPTIONS_FOR_ASSIGNED)
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    statement = repo.organization_statement(
        public=False,
        search=search,
        status="ACTIVE",
        scope=None
        if actor.permissions.intersection(OPTIONS_FOR_ALL)
        else managed_organization_scope(actor.user_id, read_only=True),
    ).with_only_columns(Organization.id, Organization.name, Organization.logo_file_id)
    rows, meta = await paginate_mappings(db, statement, pagination)
    response.headers["Cache-Control"] = "no-store"
    return {"data": rows, "meta": meta}


@router.get(
    "/organizations/{organization_id}",
    response_model=ApiResponse[OrganizationResponse],
    summary="GET admin/organizations/{organization_id}",
    description=operation_description(
        "/api/v1/admin/organizations/{organization_id}", "GET"
    ),
)
async def get(
    organization_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_any_actor_permission("organizations.read", "organizations.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
):
    await require_managed_organization(db, actor, organization_id)
    row = found(await repo.get(db, Organization, organization_id), "Organization")
    [data] = await with_related(db, OrganizationResponse, [row])
    return {"data": data}


@router.patch(
    "/organizations/{organization_id}",
    response_model=ApiResponse[OrganizationResponse],
    summary="PATCH admin/organizations/{organization_id}",
    description=operation_description(
        "/api/v1/admin/organizations/{organization_id}", "PATCH"
    ),
)
async def update(
    organization_id: uuid.UUID,
    data: OrganizationUpdate,
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "organizations.update", "organizations.update_scoped"
        )
    ),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {"data": await service.update(db, actor, organization_id, data, files)}


@router.post(
    "/organizations/{organization_id}/activate",
    response_model=ApiResponse[OrganizationResponse],
    summary="POST admin/organizations/{organization_id}/activate",
    description=operation_description(
        "/api/v1/admin/organizations/{organization_id}/activate", "POST"
    ),
)
async def activate(
    organization_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("organizations.activate")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.set_status(db, actor, organization_id, "ACTIVE")}


@router.post(
    "/organizations/{organization_id}/suspend",
    response_model=ApiResponse[OrganizationResponse],
    summary="POST admin/organizations/{organization_id}/suspend",
    description=operation_description(
        "/api/v1/admin/organizations/{organization_id}/suspend", "POST"
    ),
)
async def suspend(
    organization_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("organizations.suspend")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.set_status(db, actor, organization_id, "SUSPENDED")}


@router.delete(
    "/organizations/{organization_id}",
    response_model=ApiResponse[None],
    summary="Delete an unused Organization / Institution",
)
async def delete(
    organization_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("organizations.delete")),
    db: AsyncSession = Depends(get_db),
):
    await service.delete(db, actor, organization_id)
    return {"data": None, "message": "Organization / Institution deleted successfully"}
