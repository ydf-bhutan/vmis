"""Fill the document meaning index (Qdrant) again from PostgreSQL.

Use it when Qdrant lost its data. It only queues the work, so it is safe to repeat:
the knowledge worker does the rest, and Vimo searches by words until it has finished.
"""

import argparse
import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import register_models
from app.db.session import get_session_factory
from app.modules.knowledge.models import KnowledgeDocument
from app.modules.knowledge.repositories.jobs import request_indexing


async def request_rebuild(sessions: async_sessionmaker[AsyncSession]) -> int:
    """Every document, so that removed and archived ones leave the index too."""
    async with sessions() as db:
        documents = list(
            await db.scalars(
                select(KnowledgeDocument.id).order_by(KnowledgeDocument.id)
            )
        )
        for document_id in documents:
            await request_indexing(db, document_id)
        await db.commit()
    return len(documents)


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    register_models()
    count = asyncio.run(request_rebuild(get_session_factory()))
    print(f"Queued {count} documents. The knowledge worker will index them.")


if __name__ == "__main__":
    main()
