"""Private image URLs require domain access to the exact logo reference."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    get_actor,
    mutation,
)
from app.modules.onboarding.services.review_policy import get_programme_settings
from app.modules.organizations.models import (
    Organization,
    OrganizationRegistrationRequest,
    OrganizationType,
)
from app.modules.organizations.repositories import organizations as repo
from app.modules.organizations.services.registration import review_scope
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1", tags=["Organization logos"])


@router.get(
    "/organizations/{organization_id}/logo-url",
    response_model=ApiResponse[DownloadResponse],
)
async def organization_logo(
    organization_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    row = found(await repo.get(db, Organization, organization_id), "Organization")
    if "organizations.read" not in actor.permissions:
        actor.require("profile.read")
        kind = await db.get(OrganizationType, row.organization_type_id)
        if row.status != "ACTIVE" or kind is None or not kind.is_active:
            raise HTTPException(404, "Organization not found")
    return {"data": await download(row.logo_file_id, files, actor)}


@router.get(
    "/organization-registration-requests/{request_id}/logo-url",
    response_model=ApiResponse[DownloadResponse],
)
async def request_logo(
    request_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
    settings: Settings = Depends(get_programme_settings),
):
    row = found(
        await repo.get(db, OrganizationRegistrationRequest, request_id),
        "Organization request",
    )
    if row.applicant_user_id != actor.user_id:
        await review_scope(
            db,
            actor,
            settings,
            row,
            "organizations.requests.read_all"
            if "organizations.requests.read_all" in actor.permissions
            else "organizations.requests.read_scoped",
        )
    return {"data": await download(row.logo_file_id, files, actor)}


async def download(
    identifier: uuid.UUID | None, files: FileService, actor: WorkflowActor
) -> DownloadResponse:
    if identifier is None:
        raise HTTPException(404, "No organization logo")

    async def authorized(file):
        return (
            file.id == identifier
            and file.purpose == "ORGANIZATION_LOGO"
            and not file.is_temporary
        )

    async with mutation(files.db):
        return await files.create_domain_download_url(
            identifier, actor=actor, authorize=authorized
        )
