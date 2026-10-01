from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.schemas import PermissionRead
from app.modules.permissions.services import (
    get_permissions as fetch_permissions,
)
from app.modules.permissions.services import (
    require_permission,
)
from app.modules.users.models import User
from app.shared import PaginatedApiResponse, PaginationParams, pagination_params

router = APIRouter(prefix="/api/v1/permissions", tags=["permissions"])


@router.get("", response_model=PaginatedApiResponse[PermissionRead])
async def get_permissions(
    _: User = Depends(require_permission("permissions.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[PermissionRead]:
    permissions, meta = await fetch_permissions(session, pagination)
    return PaginatedApiResponse[PermissionRead](
        message="Permissions retrieved successfully",
        data=[PermissionRead.model_validate(permission) for permission in permissions],
        meta=meta,
    )
