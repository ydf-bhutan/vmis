"""Shared choices for filters and forms. Pages reuse these instead of adding APIs."""

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_any_actor_permission,
)
from app.modules.permissions.catalog import exceeds
from app.modules.permissions.services import require_permission
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import User
from app.modules.users.repositories.profile_lookups import active_skills
from app.modules.users.schemas.lookups import (
    AssignableRoleRead,
    LookupRead,
    PersonOption,
)
from app.modules.users.services.assignable_roles import roles_assignable_by
from app.modules.users.services.people_options import (
    PEOPLE_LISTS,
    PeoplePurpose,
    list_people,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/lookups", tags=["dashboard lookups"])


@router.get("/users", response_model=PaginatedApiResponse[PersonOption])
async def people_options(
    response: Response,
    purpose: PeoplePurpose = Query(alias="for"),
    event_id: uuid.UUID | None = None,
    search: str | None = Query(None, max_length=100),
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            *(entry.permission for entry in PEOPLE_LISTS.values())
        )
    ),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    rows, meta = await list_people(
        session, actor, purpose, pagination, search=search, event_id=event_id
    )
    response.headers["Cache-Control"] = "no-store"
    return {"data": rows, "meta": meta}


@router.get("/skills", response_model=PaginatedApiResponse[LookupRead])
async def skill_options(
    search: str = Query("", max_length=100),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    rows, meta = await active_skills(search, session, pagination)
    return {"data": rows, "meta": meta}


@router.get("/roles", response_model=ApiResponse[list[AssignableRoleRead]])
async def assignable_roles(
    actor: User = Depends(require_permission("roles.assign")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[AssignableRoleRead]]:
    """List only the roles `require_assignable_role` would accept."""
    rows, held = await roles_assignable_by(actor, session)
    return ApiResponse(
        data=[
            AssignableRoleRead.model_validate(row)
            for row in rows
            if not exceeds((grant.permission.code for grant in row.permissions), held)
        ]
    )
