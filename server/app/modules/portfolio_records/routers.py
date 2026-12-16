"""Owner workspace and staff queue; scope is rechecked for every request."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import WorkflowActor, found, get_actor
from app.modules.portfolio_records import policy, services
from app.modules.portfolio_records import repositories as repo
from app.modules.portfolio_records.models import AchievementCategory as Category
from app.modules.portfolio_records.models import PortfolioRecord as Record
from app.modules.portfolio_records.schemas import (
    CategoryInput,
    CategoryRead,
    CategoryStatusInput,
    CreateSubmission,
    Decision,
    RecordKind,
    RecordRead,
    RecordStatus,
    ReviewPolicies,
    ReviewPoliciesUpdate,
    ReviseSubmission,
    VersionInput,
)
from app.modules.skills.models import Skill
from app.modules.skills.schemas.named_catalog import SkillRead
from app.modules.users.services.avatars import avatar_download
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
    pagination_params,
)

router = APIRouter(prefix="/api/v1", tags=["Skills and achievements"])


@router.get(
    "/admin/portfolio-review-settings", response_model=ApiResponse[ReviewPolicies]
)
async def read_settings(
    actor: WorkflowActor = Depends(get_actor), db: AsyncSession = Depends(get_db)
):
    actor.require("portfolio_records.settings.read")
    return {"data": await policy.read(db)}


@router.put(
    "/admin/portfolio-review-settings", response_model=ApiResponse[ReviewPolicies]
)
async def update_settings(
    data: ReviewPoliciesUpdate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await policy.update(db, actor, data)}


@router.get("/me/portfolio-records/policy", response_model=ApiResponse[ReviewPolicies])
async def own_policy(
    actor: WorkflowActor = Depends(get_actor), db: AsyncSession = Depends(get_db)
):
    services.owner_access(actor)
    return {"data": await policy.read(db, actor=actor)}


@router.get(
    "/me/portfolio-records/options/skills",
    response_model=PaginatedApiResponse[SkillRead],
)
async def skill_options(
    search: str = Query("", max_length=100),
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    services.owner_access(actor)
    statement = select(Skill).where(Skill.is_active.is_(True))
    if search.strip():
        statement = statement.where(
            Skill.name.icontains(search.strip(), autoescape=True)
        )
    rows, meta = await paginate_statement(
        db, statement.order_by(Skill.name, Skill.id), pagination
    )
    return {"data": rows, "meta": meta}


@router.get(
    "/me/portfolio-records/options/categories",
    response_model=ApiResponse[list[CategoryRead]],
)
async def category_options(
    actor: WorkflowActor = Depends(get_actor), db: AsyncSession = Depends(get_db)
):
    services.owner_access(actor)
    rows = await db.scalars(
        select(Category).where(Category.is_active.is_(True)).order_by(Category.name)
    )
    used = {
        key: count
        for key, count in (
            (
                await db.execute(
                    select(Record.category_id, func.count(Record.id))
                    .where(
                        Record.user_id == actor.user_id,
                        Record.status.in_(services.COUNTED),
                    )
                    .group_by(Record.category_id)
                )
            ).all()
        )
    }
    return {
        "data": [
            CategoryRead.model_validate(c).model_copy(
                update={"used": used.get(c.id, 0)}
            )
            for c in rows
        ]
    }


@router.get(
    "/achievement-categories", response_model=PaginatedApiResponse[CategoryRead]
)
async def categories(
    search: str = Query("", max_length=100),
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    actor.require("achievement_categories.manage")
    statement = select(Category)
    if search.strip():
        statement = statement.where(
            Category.name.icontains(search.strip(), autoescape=True)
        )
    rows, meta = await paginate_statement(
        db, statement.order_by(Category.name, Category.id), pagination
    )
    return {"data": rows, "meta": meta}


@router.post(
    "/achievement-categories", response_model=ApiResponse[CategoryRead], status_code=201
)
async def create_category(
    data: CategoryInput,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await services.save_category(db, actor, data)}


@router.get(
    "/achievement-categories/{identifier}", response_model=ApiResponse[CategoryRead]
)
async def category(
    identifier: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    actor.require("achievement_categories.manage")
    return {"data": found(await db.get(Category, identifier), "Category")}


@router.put(
    "/achievement-categories/{identifier}", response_model=ApiResponse[CategoryRead]
)
async def update_category(
    identifier: uuid.UUID,
    data: CategoryInput,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await services.save_category(db, actor, data, identifier)}


@router.patch(
    "/achievement-categories/{identifier}/status",
    response_model=ApiResponse[CategoryRead],
)
async def update_category_status(
    identifier: uuid.UUID,
    data: CategoryStatusInput,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await services.save_category(db, actor, data, identifier)}


@router.get("/me/portfolio-records", response_model=PaginatedApiResponse[RecordRead])
async def own_records(
    kind: RecordKind | None = None,
    status: RecordStatus | None = None,
    search: str = Query("", max_length=100),
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    services.owner_access(actor)
    return await records_page(
        db, actor, pagination, owner=True, kind=kind, status=status, search=search
    )


@router.get("/portfolio-records", response_model=PaginatedApiResponse[RecordRead])
async def staff_records(
    kind: RecordKind | None = None,
    status: RecordStatus | None = None,
    search: str = Query("", max_length=100),
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return await records_page(
        db, actor, pagination, owner=False, kind=kind, status=status, search=search
    )


async def records_page(db, actor, pagination, *, owner, kind, status, search):
    statement = repo.visible(actor, owner=owner)
    if kind:
        statement = statement.where(Record.kind == kind)
    if status:
        statement = statement.where(Record.status == status)
    if search.strip():
        statement = statement.where(
            Record.title.icontains(search.strip(), autoescape=True)
        )
    rows, meta = await paginate_statement(
        db, statement.order_by(Record.submitted_at.desc(), Record.id.desc()), pagination
    )
    return {"data": await repo.read_rows(db, rows, actor), "meta": meta}


@router.post(
    "/me/portfolio-records", response_model=ApiResponse[RecordRead], status_code=201
)
async def submit(
    data: CreateSubmission,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    row = await services.create(db, actor, data, files)
    return {"data": (await repo.read_rows(db, [row], actor, detail=True))[0]}


@router.get(
    "/me/portfolio-records/{identifier}", response_model=ApiResponse[RecordRead]
)
async def own_record(
    identifier: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    services.owner_access(actor)
    row = found(
        await db.scalar(repo.visible(actor, owner=True).where(Record.id == identifier)),
        "Submission",
    )
    return {"data": (await repo.read_rows(db, [row], actor, detail=True))[0]}


@router.get("/portfolio-records/{identifier}", response_model=ApiResponse[RecordRead])
async def staff_record(
    identifier: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    row = found(
        await db.scalar(
            repo.visible(actor, owner=False).where(Record.id == identifier)
        ),
        "Submission",
    )
    return {"data": (await repo.read_rows(db, [row], actor, detail=True))[0]}


@router.put(
    "/me/portfolio-records/{identifier}/resubmit",
    response_model=ApiResponse[RecordRead],
)
async def resubmit(
    identifier: uuid.UUID,
    data: ReviseSubmission,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    row = await services.revise(db, actor, identifier, data, files)
    return {"data": (await repo.read_rows(db, [row], actor, detail=True))[0]}


@router.post(
    "/me/portfolio-records/{identifier}/withdraw",
    response_model=ApiResponse[RecordRead],
)
async def withdraw(
    identifier: uuid.UUID,
    data: VersionInput,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    row = await services.withdraw(db, actor, identifier, data.version)
    return {"data": (await repo.read_rows(db, [row], actor, detail=True))[0]}


@router.post(
    "/portfolio-records/{identifier}/decision", response_model=ApiResponse[RecordRead]
)
async def decision(
    identifier: uuid.UUID,
    data: Decision,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    row = await services.decide(db, actor, identifier, data)
    return {"data": (await repo.read_rows(db, [row], actor, detail=True))[0]}


@router.get(
    "/portfolio-records/{identifier}/avatar-url",
    response_model=ApiResponse[DownloadResponse | None],
)
async def staff_avatar(
    identifier: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    row = found(
        await db.scalar(
            repo.visible(actor, owner=False).where(Record.id == identifier)
        ),
        "Submission",
    )
    return {"data": await avatar_download(files, actor, user_id=row.user_id)}


@router.get(
    "/me/portfolio-records/{identifier}/document-url",
    response_model=ApiResponse[DownloadResponse],
)
async def own_document(
    identifier: uuid.UUID,
    preview: bool = False,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    services.owner_access(actor)
    return await document(db, files, actor, identifier, owner=True, preview=preview)


@router.get(
    "/portfolio-records/{identifier}/document-url",
    response_model=ApiResponse[DownloadResponse],
)
async def staff_document(
    identifier: uuid.UUID,
    preview: bool = False,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return await document(db, files, actor, identifier, owner=False, preview=preview)


async def document(db, files, actor, identifier, *, owner, preview):
    row = found(
        await db.scalar(
            repo.visible(actor, owner=owner).where(Record.id == identifier)
        ),
        "Submission",
    )

    async def authorize(file):
        return file.id == row.document_file_id and file.purpose == "PORTFOLIO_EVIDENCE"

    return {
        "data": await files.create_domain_download_url(
            row.document_file_id, actor=actor, authorize=authorize, preview=preview
        )
    }
