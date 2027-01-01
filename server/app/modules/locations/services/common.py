from contextlib import asynccontextmanager
from typing import Any, NoReturn

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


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


async def lock_locations(session: AsyncSession) -> None:
    """Serialize moves, rule edits and status changes until the transaction ends.

    Every location writer, including the seeders, takes this lock first. Two moves
    checked at the same time could otherwise create a loop together.
    """
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtext('locations'))"))


def apply_changes(row: Any, data: BaseModel) -> None:
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
