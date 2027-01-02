import logging
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.files.models import File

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


async def capture_file(
    db: AsyncSession,
    file: File,
    actor_id: uuid.UUID | None,
    action: str,
    *,
    reason_code: str | None = None,
) -> None:
    """Stage only the validated purpose and file ID, never the storage locator."""
    await capture(
        db,
        actor_user_id=actor_id,
        system_name="File cleanup" if actor_id is None else None,
        action=action,
        entity_type="file",
        entity_id=file.id,
        target={"name": file.purpose},
        changes={"type": file.purpose},
        outcome="failed" if reason_code else "succeeded",
        reason_code=reason_code,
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
