import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_any_actor_permission,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

from . import repositories as repo
from . import services as service
from .schemas import (
    CandidateRead,
    MembershipInput,
    ShortlistCreate,
    ShortlistRead,
    ShortlistUpdate,
    VersionInput,
)

router = APIRouter(
    prefix="/api/v1/volunteer-shortlists", tags=["Volunteer shortlisting"]
)
access = require_any_actor_permission("volunteers.read_all", "volunteers.read_scoped")


def private(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


@router.get("", response_model=PaginatedApiResponse[ShortlistRead])
async def lists(
    response: Response,
    search: str | None = Query(None, max_length=150),
    status: Literal["ACTIVE", "ARCHIVED"] | None = "ACTIVE",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    private(response)
    rows, meta = await repo.list_shortlists(
        db, actor, pagination, search=search, status=status
    )
    return {"data": rows, "meta": meta}


@router.post("", response_model=ApiResponse[ShortlistRead], status_code=201)
async def create(
    data: ShortlistCreate,
    response: Response,
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {"data": await service.create(db, actor, data)}


@router.get("/{identifier}", response_model=ApiResponse[ShortlistRead])
async def detail(
    identifier: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {
        "data": await repo.read(
            db, actor, await service.retrieve(db, actor, identifier)
        )
    }


@router.put("/{identifier}", response_model=ApiResponse[ShortlistRead])
async def update(
    identifier: uuid.UUID,
    data: ShortlistUpdate,
    response: Response,
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {"data": await service.update(db, actor, identifier, data)}


@router.post("/{identifier}/{action}", response_model=ApiResponse[ShortlistRead])
async def status(
    identifier: uuid.UUID,
    action: Literal["archive", "restore"],
    data: VersionInput,
    response: Response,
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {
        "data": await service.set_status(
            db,
            actor,
            identifier,
            data.version,
            "ARCHIVED" if action == "archive" else "ACTIVE",
        )
    }


@router.get(
    "/{identifier}/volunteers", response_model=PaginatedApiResponse[CandidateRead]
)
async def candidates(
    identifier: uuid.UUID,
    response: Response,
    search: str | None = Query(None, max_length=150),
    view: Literal["all", "shortlisted", "available"] = "all",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    private(response)
    await service.retrieve(db, actor, identifier)
    rows, meta = await repo.list_candidates(
        db, actor, identifier, pagination, search=search, view=view
    )
    return {"data": rows, "meta": meta}


@router.post(
    "/{identifier}/volunteers/{action}", response_model=ApiResponse[ShortlistRead]
)
async def members(
    identifier: uuid.UUID,
    action: Literal["add", "remove"],
    data: MembershipInput,
    response: Response,
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {
        "data": await service.change_members(
            db, actor, identifier, data, add=action == "add"
        )
    }
