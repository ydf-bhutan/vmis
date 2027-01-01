"""Put the invented sample documents into a disposable Knowledge Base.

They go through the same reading and indexing as an upload. Needs the disposable
database named by TEST_DATABASE_URL, a Qdrant made for tests, and Ollama:

    uv run python -m scripts.vimo_eval.knowledge.load_samples --qdrant http://127.0.0.1:56333
"""

import argparse
import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.knowledge.models import KnowledgeDocument, KnowledgeJob
from app.modules.knowledge.schemas.document import DocumentCreate
from app.modules.users.models import User
from scripts.vimo_eval.run import OLLAMA
from tests.support.environment import (
    configure_test_environment,
    validate_test_database_url,
)
from tests.support.factories import make_user

SAMPLES = Path(__file__).with_name("samples")


async def load(qdrant: str) -> None:
    url = os.environ["TEST_DATABASE_URL"]
    validate_test_database_url(url)
    configure_test_environment()
    register_models()
    # These need every model to be known.
    from app.modules.knowledge.repositories import documents as repo
    from app.modules.knowledge.services import documents
    from app.modules.knowledge.services.common import MANAGE
    from app.modules.knowledge.services.worker import run_job

    settings = get_settings().model_copy(
        update={"vimo_ollama_base_url": OLLAMA, "vimo_qdrant_url": qdrant}
    )
    engine = create_async_engine(url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    # Articles need no stored file.
    storage = cast(Any, SimpleNamespace())

    async def run_jobs(document_id: uuid.UUID) -> None:
        while True:
            async with sessions() as db:
                job = await db.scalar(
                    select(KnowledgeJob).where(
                        KnowledgeJob.document_id == document_id,
                        KnowledgeJob.status == "PENDING",
                    )
                )
                if job is None:
                    return
                token = uuid.uuid4()
                job.lease_token = token
                job.lease_until = datetime.now(UTC) + timedelta(minutes=5)
                await db.commit()
            await run_job(sessions, settings, storage, job.id, token)

    try:
        async with sessions() as db:
            user = await db.scalar(
                select(User).where(User.username == "knowledge-eval")
            )
            if user is None:
                user = make_user(username="knowledge-eval", email="eval@example.test")
                db.add(user)
                await db.commit()
            actor = FileActor(user.id, frozenset({MANAGE}))
            existing = set(
                await db.scalars(
                    select(KnowledgeDocument.title).where(
                        KnowledgeDocument.deleted_at.is_(None)
                    )
                )
            )
        for path in sorted(SAMPLES.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            title = text.split("\n", 1)[0].removeprefix("# ")
            if title in existing:
                print(f"already there: {title}")
                continue
            async with sessions() as db:
                document_id = await documents.create(
                    FileService(db, settings, storage),
                    actor,
                    DocumentCreate(
                        title=title,
                        category="OTHER",
                        access_all=True,
                        role_ids=[],
                        content=text,
                    ),
                )
            await run_jobs(document_id)
            async with sessions() as db:
                version = (await repo.latest_versions(db, [document_id]))[document_id]
                await documents.publish(db, actor, document_id, version.id)
            await run_jobs(document_id)
            print(f"published: {title}")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qdrant", required=True)
    asyncio.run(load(parser.parse_args().qdrant))


if __name__ == "__main__":
    main()
