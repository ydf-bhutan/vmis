"""Username allocation and advisory availability; uniqueness is enforced by PostgreSQL."""

import re
import unicodedata
import uuid

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.repositories.users import username_taken


def generated_username(
    first_name: str, middle_name: str | None, last_name: str | None
) -> str:
    name = " ".join(part for part in (first_name, middle_name, last_name) if part)
    ascii_name = (
        unicodedata.normalize("NFKD", name)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    prefix = (
        re.sub(r"[^a-z0-9]+", ".", ascii_name).strip(".")[:60].rstrip(".")
        or "volunteer"
    )
    return f"{prefix}.{uuid.uuid4().hex[:12]}"


def is_username_conflict(error: IntegrityError) -> bool:
    original = error.orig
    cause = getattr(original, "__cause__", None)
    return any(
        getattr(candidate, "constraint_name", None) == "uq_users_username_lower"
        for candidate in (original, cause)
    )


async def availability(db: AsyncSession, user_id: uuid.UUID, username: str) -> bool:
    return not await username_taken(db, username, exclude_user_id=user_id)


async def ensure_available(db: AsyncSession, user_id: uuid.UUID, username: str) -> None:
    if not await availability(db, user_id, username):
        raise username_conflict()


def username_conflict() -> HTTPException:
    return HTTPException(
        409,
        {
            "code": "USERNAME_TAKEN",
            "message": "This username is already in use. Choose another username.",
        },
    )
