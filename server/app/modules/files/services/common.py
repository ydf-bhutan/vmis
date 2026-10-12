import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger("vmis.files")


def audit(operation: str, file_id: Any, user_id: Any = None, **fields: Any) -> None:
    # Hook for future audit/metrics infrastructure. URLs, object keys and content are excluded.
    logger.info(
        "file_event",
        extra={
            "operation": operation,
            "file_id": str(file_id),
            "actor_id": str(user_id) if user_id else None,
            **fields,
        },
    )


@asynccontextmanager
async def mutation(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "File record constraint conflict") from None
    except BaseException:
        await db.rollback()
        raise
