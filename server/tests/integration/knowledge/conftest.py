"""Worker tests commit for real, so they clean up after themselves."""

import uuid

import pytest_asyncio
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.modules.audit.models import AuditOutbox
from app.modules.files.policies.access import FileActor
from app.modules.knowledge.models import (
    KnowledgeDocument,
    KnowledgeGuide,
    KnowledgeGuideVector,
    KnowledgeJob,
)
from app.modules.users.models import User, UserStatus


@pytest_asyncio.fixture
async def worker(test_database_url):
    """Independent sessions, as the API and the worker have in production."""
    engine = create_async_engine(test_database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    user_id = uuid.uuid4()
    async with sessions() as db:
        db.add(
            User(
                id=user_id,
                email=f"knowledge-{user_id}@example.com",
                username=f"knowledge-{user_id}",
                password_hash="test-not-for-login",
                status=UserStatus.ACTIVE,
            )
        )
        await db.commit()
    try:
        yield (
            sessions,
            FileActor(user_id, frozenset({"knowledge.read", "knowledge.manage"})),
        )
    finally:
        async with sessions() as db:
            await db.execute(delete(KnowledgeJob))
            await db.execute(delete(KnowledgeDocument))
            await db.execute(delete(KnowledgeGuide))
            await db.execute(delete(KnowledgeGuideVector))
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["actor_user_id"].astext == str(user_id)
                )
            )
            await db.execute(delete(User).where(User.id == user_id))
            await db.commit()
        await engine.dispose()
