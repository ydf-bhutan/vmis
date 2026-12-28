import uuid
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.capture import record_access
from app.modules.coordinators.services.scope import managed_organization_scope
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_any_actor_permission,
)
from app.modules.organizations.models import Organization
from app.modules.volunteers.repositories.person_filters import validate_person_filters
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

from . import report, selection
from . import repositories as repo
from . import services as service
from .schemas import (
    AssignmentType,
    CandidateRead,
    GenderCode,
    MembershipInput,
    SelectionApply,
    SelectionInput,
    SelectionPreview,
    SelectionResultRead,
    SelectionSummary,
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


@router.delete("/{identifier}", status_code=204)
async def delete_shortlist(
    identifier: uuid.UUID,
    data: VersionInput,
    response: Response,
    kind: ShortlistKind = "volunteer",
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    await service.delete_shortlist(db, actor, identifier, data.version, kind=kind)


@router.post(
    "/{identifier}/selection/preview", response_model=ApiResponse[SelectionPreview]
)
async def preview_selection(
    identifier: uuid.UUID,
    data: SelectionInput,
    response: Response,
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {"data": await selection.preview(db, actor, identifier, data)}


@router.post(
    "/{identifier}/selection/apply", response_model=ApiResponse[SelectionSummary]
)
async def apply_selection(
    identifier: uuid.UUID,
    data: SelectionApply,
    response: Response,
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return {"data": await selection.apply(db, actor, identifier, data)}


@router.get(
    "/{identifier}/selection/report",
    responses={200: {"content": {"application/pdf": {}}}},
    response_class=Response,
)
async def selection_report(
    identifier: uuid.UUID,
    run_id: uuid.UUID | None = None,
    current: bool = False,
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    run_id, pdf = await report.download(db, actor, identifier, run_id, current=current)
    await record_access(
        db,
        actor.user_id,
        "report_exported",
        "volunteer_shortlist",
        identifier,
        {"format": "pdf", "type": "current_members" if current else "selection_run"},
    )
    response = Response(
        pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="volunteer-selection-{run_id}.pdf"'
        },
    )
    private(response)
    return response


@router.get(
    "/{identifier}/selection/results",
    response_model=PaginatedApiResponse[SelectionResultRead],
)
async def selection_results(
    identifier: uuid.UUID,
    response: Response,
    group: Literal["selected", "waitlist"] = "selected",
    run_id: uuid.UUID | None = None,
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(access),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    rows, meta = await selection.list_results(
        db, actor, identifier, group, pagination, run_id
    )
    return {"data": rows, "meta": meta}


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
    country_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    qualification_id: uuid.UUID | None = None,
    min_age: Annotated[int | None, Query(ge=0, le=120)] = None,
    max_age: Annotated[int | None, Query(ge=0, le=120)] = None,
    skill_id: uuid.UUID | None = None,
    gender: GenderCode | None = None,
    min_events: Annotated[int | None, Query(ge=1, le=10000)] = None,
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
    if (gender is not None or min_events is not None) and kind != "volunteer":
        raise HTTPException(422, "These criteria apply to volunteer shortlists")
    if min_events is not None:
        actor.require("hours.read")
    if organization_id is not None:
        if kind != "volunteer":
            raise HTTPException(
                422, "Organization filter applies to volunteer shortlists"
            )
        if "volunteers.read_all" not in actor.permissions and (
            await db.scalar(
                select(Organization.id).where(
                    Organization.id == organization_id,
                    managed_organization_scope(actor.user_id),
                )
            )
            is None
        ):
            raise HTTPException(404, "Organization / Institution not found")
    validate_person_filters(
        actor,
        skill_id=skill_id,
        min_age=min_age,
        max_age=max_age,
        min_hours=min_hours,
        max_hours=max_hours,
    )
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
        country_id=country_id,
        location_id=location_id,
        organization_id=organization_id,
        qualification_id=qualification_id,
        min_age=min_age,
        max_age=max_age,
        gender=gender,
        min_events=min_events,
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
