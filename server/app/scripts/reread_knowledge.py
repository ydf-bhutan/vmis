"""Read stored documents again after the document reader was improved.

It only queues the work, so it is safe to repeat: a document that was already read by
the current reader is skipped. A published document stays in use while it is read, and
keeps its old text if reading fails.
"""

import argparse
import asyncio

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import register_models
from app.db.session import get_session_factory
from app.modules.knowledge.constants import VersionStatus
from app.modules.knowledge.models import KnowledgeDocument, KnowledgeVersion
from app.modules.knowledge.readers.blocks import READER_VERSION
from app.modules.knowledge.repositories.jobs import request_processing


async def request_reread(sessions: async_sessionmaker[AsyncSession]) -> int:
    """The published and the newest version of every document an older reader read."""
    newest = (
        select(
            KnowledgeVersion.document_id,
            func.max(KnowledgeVersion.number).label("number"),
        )
        .group_by(KnowledgeVersion.document_id)
        .subquery()
    )
    async with sessions() as db:
        rows = (
            await db.execute(
                select(KnowledgeVersion.document_id, KnowledgeVersion.id)
                .join(
                    KnowledgeDocument,
                    KnowledgeDocument.id == KnowledgeVersion.document_id,
                )
                .join(newest, newest.c.document_id == KnowledgeVersion.document_id)
                .where(
                    KnowledgeDocument.deleted_at.is_(None),
                    KnowledgeVersion.status == VersionStatus.READY,
                    KnowledgeVersion.reader_version < READER_VERSION,
                    or_(
                        KnowledgeVersion.id == KnowledgeDocument.published_version_id,
                        KnowledgeVersion.number == newest.c.number,
                    ),
                )
                .order_by(KnowledgeVersion.id)
            )
        ).all()
        for document_id, version_id in rows:
            await request_processing(db, document_id, version_id)
        await db.commit()
    return len(rows)


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    register_models()
    count = asyncio.run(request_reread(get_session_factory()))
    print(f"Queued {count} document versions. The knowledge worker will read them.")


if __name__ == "__main__":
    main()
