import uuid
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.assistant.services.provider_access import (
    active_provider,
    consume_request,
)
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
from .intent import IntentRequest, ShortlistIntent, interpret, provider_criteria
from .schemas import (
    AssignmentType,
    CandidateRead,
    MembershipInput,
    ShortlistCreate,
    ShortlistKind,
    ShortlistRead,
    ShortlistUpdate,
    VersionInput,
)

router = APIRouter(
    prefix="/api/v1/volunteer-shortlists", tags=["Volunteer shortlisting"]
)
access = require_any_actor_permission(
    "volunteers.read_all", "volunteers.read_scoped", "coordinators.assignments.read"
)


def private(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


@router.get("", response_model=PaginatedApiResponse[ShortlistRead])
async def lists(
    response: Response,
    search: str | None = Query(None, max_length=150),
    status: Literal["ACTIVE", "ARCHIVED"] | None = "ACTIVE",
    kind: ShortlistKind = "volunteer",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    private(response)
    service.require_access(actor, kind)
    rows, meta = await repo.list_shortlists(
        db, actor, pagination, search=search, status=status, kind=kind
    )
    return {"data": rows, "meta": meta}


@router.post("", response_model=ApiResponse[ShortlistRead], status_code=201)
async def create(
    data: ShortlistCreate,
    response: Response,
    kind: ShortlistKind = "volunteer",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {"data": await service.create(db, actor, data, kind=kind)}


@router.get("/{identifier}", response_model=ApiResponse[ShortlistRead])
async def detail(
    identifier: uuid.UUID,
    response: Response,
    kind: ShortlistKind = "volunteer",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {
        "data": await repo.read(
            db, actor, await service.retrieve(db, actor, identifier, kind=kind)
        )
    }


@router.put("/{identifier}", response_model=ApiResponse[ShortlistRead])
async def update(
    identifier: uuid.UUID,
    data: ShortlistUpdate,
    response: Response,
    kind: ShortlistKind = "volunteer",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {"data": await service.update(db, actor, identifier, data, kind=kind)}


@router.post("/{identifier}/interpret", response_model=ApiResponse[ShortlistIntent])
async def interpret_request(
    identifier: uuid.UUID,
    data: IntentRequest,
    response: Response,
    request: Request,
    kind: ShortlistKind = "volunteer",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    private(response)
    await service.retrieve(db, actor, identifier, kind=kind)
    config, _ = await active_provider(db, settings)
    if config.provider == "ollama" or not config.url.startswith("https://"):
        raise HTTPException(
            503, "Select an online provider in Vimo settings to search shortlists."
        )
    criteria, skill = await provider_criteria(db, data.request, actor.permissions)
    await consume_request(db, settings, actor.user_id)
    await db.commit()
    return {
        "data": await interpret(
            config,
            request.app.state.assistant_runtime.http,
            criteria,
            skill,
            kind,
            actor.permissions,
        )
    }


@router.post("/{identifier}/{action}", response_model=ApiResponse[ShortlistRead])
async def status(
    identifier: uuid.UUID,
    action: Literal["archive", "restore"],
    data: VersionInput,
    response: Response,
    kind: ShortlistKind = "volunteer",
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
            kind=kind,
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
    kind: ShortlistKind = "volunteer",
    assignment_type: AssignmentType | None = None,
    skill_id: uuid.UUID | None = None,
    min_hours: Decimal | None = Query(None, ge=0, le=1000000, decimal_places=2),
    max_hours: Decimal | None = Query(None, ge=0, le=1000000, decimal_places=2),
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    private(response)
    await service.retrieve(db, actor, identifier, kind=kind)
    if assignment_type is not None and kind != "coordinator":
        raise HTTPException(422, "Assignment type applies to coordinator shortlists")
    if skill_id is not None:
        actor.require("skills.read")
    if min_hours is not None or max_hours is not None:
        actor.require("hours.read")
    if min_hours is not None and max_hours is not None and min_hours > max_hours:
        raise HTTPException(422, "Minimum hours cannot exceed maximum hours")
    rows, meta = await repo.list_candidates(
        db,
        actor,
        identifier,
        pagination,
        search=search,
        view=view,
        skill_id=skill_id,
        min_hours=min_hours,
        max_hours=max_hours,
        kind=kind,
        assignment_type=assignment_type,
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
    kind: ShortlistKind = "volunteer",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {
        "data": await service.change_members(
            db, actor, identifier, data, add=action == "add", kind=kind
        )
    }
