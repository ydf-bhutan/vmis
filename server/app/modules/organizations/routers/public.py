import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.db.session import get_db
from app.modules.onboarding.services.common import found
from app.modules.organizations import repositories as repo
from app.modules.organizations.models import Organization, OrganizationType
from app.modules.organizations.schemas import (
    OrganizationOption,
    OrganizationPublicDetails,
    OrganizationSummary,
    OrganizationTypeResponse,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
    pagination_params,
)
from app.shared.responses import paginate_mappings

router = APIRouter(prefix="/api/v1", tags=["organizations (public)"])


@router.get(
    "/organization-types",
    response_model=ApiResponse[list[OrganizationTypeResponse]],
    summary="Active organization types",
)
async def types(db: AsyncSession = Depends(get_db)):
    return {
        "data": list(
            (
                await db.scalars(
                    select(OrganizationType)
                    .where(OrganizationType.is_active.is_(True))
                    .order_by(OrganizationType.name, OrganizationType.id)
                )
            ).all()
        )
    }


@router.get(
    "/organizations",
    response_model=PaginatedApiResponse[OrganizationSummary],
    summary="Search accepted active organizations",
)
async def organizations(
    search: str | None = Query(None, max_length=255),
    organization_type_id: uuid.UUID | None = None,
    organization_type_code: str | None = Query(None, max_length=50),
    location_id: uuid.UUID | None = None,
    country_id: uuid.UUID | None = None,
    include_descendants: bool = False,
    include_unlocated: bool = False,
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    statement = repo.organization_statement(
        public=True,
        search=search,
        type_id=organization_type_id,
        type_code=organization_type_code,
        location_id=location_id,
        country_id=country_id,
        include_descendants=include_descendants,
        include_unlocated=include_unlocated,
    )
    statement = statement.options(
        defer(Organization.vision), defer(Organization.mission)
    )
    rows, meta = await paginate_statement(db, statement, pagination)
    return {"data": rows, "meta": meta}


@router.get(
    "/organizations/options", response_model=PaginatedApiResponse[OrganizationOption]
)
async def public_organization_options(
    search: str | None = Query(None, max_length=255),
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    statement = repo.organization_statement(
        public=True, search=search
    ).with_only_columns(Organization.id, Organization.name, Organization.logo_file_id)
    rows, meta = await paginate_mappings(db, statement, pagination)
    return {"data": rows, "meta": meta}


@router.get(
    "/organizations/{organization_id}",
    response_model=ApiResponse[OrganizationPublicDetails],
    summary="Public organization details",
)
async def organization(organization_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    row = found(await repo.get(db, Organization, organization_id), "Organization")
    kind = await db.get(OrganizationType, row.organization_type_id)
    if row.status != "ACTIVE" or kind is None or not kind.is_active:
        raise HTTPException(404, "Organization not found")
    return {"data": row}
