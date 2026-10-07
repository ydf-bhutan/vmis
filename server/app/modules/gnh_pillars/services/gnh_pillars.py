import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit_logs.services import record_audit_log
from app.modules.gnh_pillars.models import GNHPillar
from app.modules.gnh_pillars.repositories import (
    get_gnh_pillar_by_id,
    get_gnh_pillar_by_name,
    get_next_pillar_no,
    list_gnh_pillars,
)
from app.modules.gnh_pillars.schemas import (
    GNHPillarCreate,
    GNHPillarUpdate,
)
from app.shared import PaginationMeta, PaginationParams


async def get_gnh_pillars(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None = None,
) -> tuple[list[GNHPillar], PaginationMeta]:

    return await list_gnh_pillars(
        session,
        pagination,
        search=search,
    )


async def get_gnh_pillar(
    session: AsyncSession,
    gnh_pillar_id: uuid.UUID,
) -> GNHPillar:

    pillar = await get_gnh_pillar_by_id(
        session,
        gnh_pillar_id,
    )

    if pillar is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GNH pillar not found",
        )

    return pillar


async def create_gnh_pillar(
    session: AsyncSession,
    payload: GNHPillarCreate,
    actor_user_id: uuid.UUID,
) -> GNHPillar:

    name = payload.name.strip()

    existing = await get_gnh_pillar_by_name(
        session,
        name,
    )

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="GNH pillar with this name already exists",
        )

    pillar_no = await get_next_pillar_no(session)

    pillar = GNHPillar(
        pillar_no=pillar_no,
        name=name,
        description=(
            payload.description.strip()
            if payload.description
            else None
        ),
    )

    session.add(pillar)
    await session.flush()

    await record_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="CREATED_GNH_PILLAR",
        module="GNH Pillar Management",
        target_type="GNH_PILLAR",
        target_id=str(pillar.id),
        status="SUCCESS",
        after_data={
            "pillar_no": pillar.pillar_no,
            "name": pillar.name,
            "description": pillar.description,
        },
    )

    await session.commit()
    await session.refresh(pillar)

    return pillar


async def update_gnh_pillar(
    session: AsyncSession,
    gnh_pillar_id: uuid.UUID,
    payload: GNHPillarUpdate,
    actor_user_id: uuid.UUID,
) -> GNHPillar:

    pillar = await get_gnh_pillar(
        session,
        gnh_pillar_id,
    )

    before_data = {
        "name": pillar.name,
        "description": pillar.description,
    }

    if payload.name is not None:
        new_name = payload.name.strip()

        duplicate = await get_gnh_pillar_by_name(
            session,
            new_name,
        )

        if duplicate is not None and duplicate.id != pillar.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="GNH pillar with this name already exists",
            )

        pillar.name = new_name

    if payload.description is not None:
        pillar.description = payload.description.strip()

    await session.flush()

    await record_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="UPDATED_GNH_PILLAR",
        module="GNH Pillar Management",
        target_type="GNH_PILLAR",
        target_id=str(pillar.id),
        status="SUCCESS",
        before_data=before_data,
        after_data={
            "name": pillar.name,
            "description": pillar.description,
        },
    )


    await session.commit()
    await session.refresh(pillar)

    return pillar

async def delete_gnh_pillar(
    session: AsyncSession,
    gnh_pillar_id: uuid.UUID,
    actor_user_id: uuid.UUID,
) -> None:

    pillar = await get_gnh_pillar(
        session,
        gnh_pillar_id,
    )

    before_data = {
        "pillar_no": pillar.pillar_no,
        "name": pillar.name,
        "description": pillar.description,
    }

    await session.delete(pillar)

    await record_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="DELETED_GNH_PILLAR",
        module="GNH Pillar Management",
        target_type="GNH_PILLAR",
        target_id=str(gnh_pillar_id),
        status="SUCCESS",
        before_data=before_data,
    )

    await session.commit()
