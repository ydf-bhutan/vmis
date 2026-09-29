from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.shared import PaginatedApiResponse, PaginationParams, pagination_params
from app.modules.permissions.services.authorization import require_permission
from app.modules.roles.schemas import RoleRead
from app.modules.roles.services import get_roles as fetch_roles
from app.modules.users.models import User

router = APIRouter(prefix="/api/v1/roles", tags=["roles"])


@router.get("", response_model=PaginatedApiResponse[RoleRead])
async def get_roles(
    _: User = Depends(require_permission("roles.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[RoleRead]:
    roles, meta = await fetch_roles(session, pagination)
    data = [
        RoleRead(
            id=role.id,
            code=role.code,
            name=role.name,
            description=role.description,
            is_system_role=role.is_system_role,
            is_active=role.is_active,
            permissions=[association.permission.code for association in role.permissions],
        )
        for role in roles
    ]
    return PaginatedApiResponse[RoleRead](
        message="Roles retrieved successfully", data=data, meta=meta
    )
