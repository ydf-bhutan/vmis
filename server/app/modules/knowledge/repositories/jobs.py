"""Request durable background work inside the caller's transaction."""

import uuid

from sqlalchemy import func, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.constants import JobKind, JobStatus
from app.modules.knowledge.models import KnowledgeJob


async def request_processing(
    db: AsyncSession, document_id: uuid.UUID, version_id: uuid.UUID
) -> None:
    await _request(db, JobKind.PROCESS, document_id, version_id)


async def request_indexing(db: AsyncSession, document_id: uuid.UUID) -> None:
    await _request(db, JobKind.INDEX, document_id, None)


async def _request(
    db: AsyncSession,
    kind: JobKind,
    document_id: uuid.UUID,
    version_id: uuid.UUID | None,
) -> None:
    """One row per target: asking again restarts it, also while it is running."""
    process = kind == JobKind.PROCESS
    statement = insert(KnowledgeJob).values(
        kind=kind, document_id=document_id, version_id=version_id
    )
    await db.execute(
        statement.on_conflict_do_update(
            index_elements=[
                KnowledgeJob.version_id if process else KnowledgeJob.document_id
            ],
            index_where=text(f"kind = '{kind.value}'"),
            set_={
                "status": JobStatus.PENDING,
                "generation": KnowledgeJob.generation + 1,
                "attempts": 0,
                "lease_token": None,
                "lease_until": None,
                "next_attempt_at": func.now(),
                "last_error": None,
                "updated_at": func.now(),
            },
        )
    )
