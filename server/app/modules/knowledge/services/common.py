"""Shared transaction, audit and lookup helpers."""

import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.files.policies.access import FileActor
from app.modules.knowledge.models import KnowledgeDocument
from app.modules.knowledge.repositories import documents as repo

MANAGE = "knowledge.manage"


@asynccontextmanager
async def write(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            409, "This change conflicts with a newer one. Reload and try again."
        ) from exc
    except BaseException:
        await db.rollback()
        raise


async def audit(
    db: AsyncSession,
    actor: FileActor,
    row: KnowledgeDocument,
    action: str,
    changes: dict[str, Any],
) -> None:
    """Stage one event. Document text and file names stay out."""
    await capture(
        db,
        actor_user_id=actor.user_id,
        action=f"knowledge_document_{action}",
        entity_type="knowledge_document",
        entity_id=row.id,
        changes=changes,
    )


async def retrieve(
    db: AsyncSession, document_id: uuid.UUID, *, lock: bool = False
) -> KnowledgeDocument:
    row = await repo.get(db, document_id, lock=lock)
    if row is None:
        raise HTTPException(404, "Document not found")
    return row
