import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit_logs.services import record_audit_log
from app.modules.focus_areas.models import FocusArea
from app.modules.focus_areas.repositories import (
    get_focus_area_by_id,
    get_focus_area_by_name,
    list_focus_areas,
)
from app.modules.focus_areas.schemas import (
    FocusAreaCreate,
    FocusAreaUpdate,
)
from app.shared import PaginationMeta, PaginationParams


async def get_focus_areas(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None = None,
) -> tuple[list[FocusArea], PaginationMeta]:

    return await list_focus_areas(
        session,
        pagination,
        search=search,
    )


async def get_focus_area(
    session: AsyncSession,
    focus_area_id: uuid.UUID,
) -> FocusArea:

    focus_area = await get_focus_area_by_id(
        session,
        focus_area_id,
    )

    if focus_area is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Focus area not found",
        )

    return focus_area


async def create_focus_area(
    session: AsyncSession,
    payload: FocusAreaCreate,
    actor_user_id: uuid.UUID,
) -> FocusArea:

    name = payload.name.strip()

    existing = await get_focus_area_by_name(
        session,
        name,
    )

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Focus area with this name already exists",
        )

    focus_area = FocusArea(
        name=name,
        description=(
            payload.description.strip()
            if payload.description
            else None
        ),
    )

    session.add(focus_area)
    await session.flush()

    await record_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="CREATED_FOCUS_AREA",
        module="Focus Area Management",
        target_type="FOCUS_AREA",
        target_id=str(focus_area.id),
        status="SUCCESS",
        after_data={
            "name": focus_area.name,
            "description": focus_area.description,
        },
    )

    await session.commit()
    await session.refresh(focus_area)

    return focus_area


async def update_focus_area(
    session: AsyncSession,
    focus_area_id: uuid.UUID,
    payload: FocusAreaUpdate,
    actor_user_id: uuid.UUID,
) -> FocusArea:

    focus_area = await get_focus_area(
        session,
        focus_area_id,
    )

    before_data = {
        "name": focus_area.name,
        "description": focus_area.description,
    }

    if payload.name is not None:
        new_name = payload.name.strip()

        duplicate = await get_focus_area_by_name(
            session,
            new_name,
        )

        if duplicate is not None and duplicate.id != focus_area.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Focus area with this name already exists",
            )

        focus_area.name = new_name

    if payload.description is not None:
        focus_area.description = payload.description.strip()

    await session.flush()

    await record_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="UPDATED_FOCUS_AREA",
        module="Focus Area Management",
        target_type="FOCUS_AREA",
        target_id=str(focus_area.id),
        status="SUCCESS",
        before_data=before_data,
        after_data={
            "name": focus_area.name,
            "description": focus_area.description,
        },
    )

    await session.commit()
    await session.refresh(focus_area)

    return focus_area


async def delete_focus_area(
    session: AsyncSession,
    focus_area_id: uuid.UUID,
    actor_user_id: uuid.UUID,
) -> None:

    focus_area = await get_focus_area(
        session,
        focus_area_id,
    )

    before_data = {
        "name": focus_area.name,
        "description": focus_area.description,
    }

    await session.delete(focus_area)

    await record_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="DELETED_FOCUS_AREA",
        module="Focus Area Management",
        target_type="FOCUS_AREA",
        target_id=str(focus_area_id),
        status="SUCCESS",
        before_data=before_data,
    )

    await session.commit()
