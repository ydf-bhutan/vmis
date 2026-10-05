import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.resources.models import VolunteerTerm
from app.modules.resources.repositories import (
    find_volunteer_term_by_name,
    list_volunteer_terms,
<<<<<<< HEAD
=======
    volunteer_term_has_users,
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
)
from app.modules.resources.repositories import (
    get_volunteer_term as find_volunteer_term,
)
from app.modules.resources.schemas import VolunteerTermCreate, VolunteerTermUpdate
from app.shared import PaginationMeta, PaginationParams


async def get_volunteer_terms(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[VolunteerTerm], PaginationMeta]:
    return await list_volunteer_terms(
        session, pagination, search, is_active, sort_by, sort_order
    )


async def get_volunteer_term(
    session: AsyncSession, term_id: uuid.UUID
) -> VolunteerTerm:
    term = await find_volunteer_term(session, term_id)
    if term is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Volunteer term not found")
    return term


async def create_volunteer_term(
    session: AsyncSession, data: VolunteerTermCreate
) -> VolunteerTerm:
    if await find_volunteer_term_by_name(session, data.name):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Volunteer term name already exists"
        )
    term = VolunteerTerm(**data.model_dump(), is_active=True)
    session.add(term)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Volunteer term name already exists"
        ) from exc
<<<<<<< HEAD
=======
    await session.refresh(term, attribute_names=["updated_at"])
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
    return term


async def update_volunteer_term(
    session: AsyncSession, term_id: uuid.UUID, data: VolunteerTermUpdate
) -> VolunteerTerm:
    term = await find_volunteer_term(session, term_id, for_update=True)
    if term is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Volunteer term not found")
    if await find_volunteer_term_by_name(session, data.name, exclude_id=term.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Volunteer term name already exists"
        )
    term.name = data.name
    term.description = data.description
    term.duration_years = data.duration_years
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Volunteer term name already exists"
        ) from exc
<<<<<<< HEAD
=======
    await session.refresh(term, attribute_names=["updated_at"])
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
    return term


async def set_volunteer_term_status(
    session: AsyncSession, term_id: uuid.UUID, is_active: bool
) -> VolunteerTerm:
    term = await find_volunteer_term(session, term_id, for_update=True)
    if term is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Volunteer term not found")
    term.is_active = is_active
    await session.commit()
<<<<<<< HEAD
    return term
=======
    await session.refresh(term, attribute_names=["updated_at"])
    return term


async def delete_volunteer_term(session: AsyncSession, term_id: uuid.UUID) -> None:
    term = await find_volunteer_term(session, term_id, for_update=True)
    if term is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Volunteer term not found")
    if await volunteer_term_has_users(session, term.name):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This volunteer term cannot be deleted because it is assigned to one "
            "or more users. Update those users before deleting this term.",
        )
    await session.delete(term)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This volunteer term cannot be deleted because it is in use.",
        ) from exc
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
