import uuid
from contextlib import asynccontextmanager
from typing import Any, NoReturn

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.models import Country
from app.modules.locations.repositories import country_repository as countries


def conflict(detail: str) -> NoReturn:
    raise HTTPException(409, detail)


def found[T](value: T | None, label: str) -> T:
    if value is None:
        raise HTTPException(404, f"{label} not found")
    return value


@asynccontextmanager
async def mutation(session: AsyncSession):
    # Auth dependencies may already have opened this request's transaction.
    try:
        yield
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            409, "Geography constraint conflict; check duplicates and references"
        ) from exc
    except BaseException:
        await session.rollback()
        raise


async def lock_country(session: AsyncSession, country_id: uuid.UUID) -> Country:
    # One country row lock serializes moves, rule edits, and lifecycle changes.
    # Every geography writer (including seeders) takes this lock first.
    return found(await countries.get_by_id(session, country_id, lock=True), "Country")


def apply_changes(row: Any, data: BaseModel) -> None:
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
