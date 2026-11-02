import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.coordinators.models import CoordinatorApplicationDraft
from app.modules.coordinators.schemas.drafts import (
    CoordinatorDraftRead,
    CoordinatorDraftSave,
    CoordinatorKind,
)
from app.modules.coordinators.services import drafts as service
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.shared import ApiResponse

router = APIRouter(
    prefix="/api/v1/me/coordinator-application-drafts",
    tags=["coordinator application drafts"],
)


@router.delete("/{draft_id}", response_model=ApiResponse[None])
async def discard(
    draft_id: uuid.UUID,
    version: int = Query(ge=1),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    await service.discard(db, actor, draft_id, version)
    return {"data": None}


@router.get("", response_model=ApiResponse[list[CoordinatorDraftRead]])
async def own(
    actor: WorkflowActor = Depends(get_actor), db: AsyncSession = Depends(get_db)
):
    rows = await db.scalars(
        select(CoordinatorApplicationDraft)
        .where(CoordinatorApplicationDraft.applicant_user_id == actor.user_id)
        .order_by(CoordinatorApplicationDraft.updated_at.desc())
    )
    return {"data": [await service.detail(db, row) for row in rows]}


@router.post("/{kind}", response_model=ApiResponse[CoordinatorDraftRead])
async def start(
    kind: CoordinatorKind,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.detail(db, await service.start(db, actor, kind))}


@router.put("/{draft_id}", response_model=ApiResponse[CoordinatorDraftRead])
async def save(
    draft_id: uuid.UUID,
    data: CoordinatorDraftSave,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await service.detail(
            db, await service.save(db, actor, draft_id, data, files)
        )
    }
