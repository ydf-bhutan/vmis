"""Saved answers stay readable only while their documents may still be used."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import delete, select, update

from app.modules.assistant.models import AssistantConversationTurn as Turn
from app.modules.assistant.models import AssistantSettings
from app.modules.assistant.services import conversations, memory
from app.modules.assistant.services.evidence import Evidence
from app.modules.knowledge.schemas.document import DocumentUpdate, VersionCreate
from app.modules.knowledge.schemas.guide import GuideUpdate
from app.modules.knowledge.services import documents, guide_editing
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User
from tests.integration.knowledge.test_search import LOANS, publish
from tests.integration.knowledge.test_worker import add, files

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def vimo_enabled(worker):
    sessions, _ = worker
    async with sessions() as db:
        db.add(
            AssistantSettings(id=1, provider="ollama", model="fixture", enabled=True)
        )
        await db.commit()
    yield
    async with sessions() as db:
        await db.execute(delete(AssistantSettings))
        await db.commit()


async def replay(sessions, user_id, turn):
    """What the person sees again, and what the model is given."""
    async with sessions() as db:
        user = await db.get(User, user_id)
        access = await conversations.replay_access(db, user, [turn])
    evidence = Evidence()
    sent = memory.messages_for_model("Next", [turn], access, evidence, None, 0)
    return access.allows(turn.evidence), [item.content for item in sent], evidence


async def test_an_answer_follows_its_document(worker, vimo_enabled):
    sessions, actor = worker
    async with sessions() as db:
        roles = {
            row.code: row.id
            for row in await db.scalars(
                select(Role).where(Role.code.in_(["ADMIN", "CLUSTER_COORDINATOR"]))
            )
        }
        await db.execute(
            update(UserRole)
            .where(UserRole.user_id == actor.user_id)
            .values(role_id=roles["ADMIN"])
        )
        await db.commit()
    document_id = await add(sessions, actor, LOANS, title="Equipment guide")
    await publish(sessions, actor, document_id)
    async with sessions() as db:
        first = (await documents.repo.latest_versions(db, [document_id]))[document_id]
    turn = Turn(
        id=uuid.uuid4(),
        position=1,
        prompt="How long can I borrow a projector?",
        answer="Two days.",
        evidence={"documents": {str(document_id): str(first.id)}},
    )

    shown, sent, evidence = await replay(sessions, actor.user_id, turn)
    assert shown and "Two days." in sent
    # A reply that builds on it depends on the same document.
    assert evidence.documents == turn.evidence["documents"]

    # After a new version the owner still sees the answer; the model asks again.
    async with sessions() as db:
        await documents.replace(
            files(db), actor, document_id, VersionCreate(content=LOANS + "\nNew.\n")
        )
    await publish(sessions, actor, document_id)
    shown, sent, evidence = await replay(sessions, actor.user_id, turn)
    assert shown and "Two days." not in sent and not evidence.documents

    # Limited to a role this person does not have.
    async with sessions() as db:
        await documents.update(
            db,
            actor,
            document_id,
            DocumentUpdate(
                title="Equipment guide",
                category="PROCEDURES",
                access_all=False,
                role_ids=[roles["CLUSTER_COORDINATOR"]],
            ),
        )
    shown, sent, _ = await replay(sessions, actor.user_id, turn)
    assert not shown and "Two days." not in sent


async def test_an_answer_follows_its_guide(worker, vimo_enabled):
    sessions, actor = worker
    turn = Turn(
        id=uuid.uuid4(),
        position=1,
        prompt="How do I change my password?",
        answer="Open Security.",
        evidence={"guides": {"account.change_password": 1}},
    )

    async def save(*, revision, content="Open Security and follow the steps.", on=True):
        async with sessions() as db:
            await guide_editing.update_guide(
                db,
                actor,
                "account.change_password",
                GuideUpdate(
                    title="Change your password",
                    content=content,
                    is_active=on,
                    revision=revision,
                ),
            )

    async with sessions() as db:
        guide = await guide_editing.read_guide(db, "account.change_password")
        turn.evidence["guides"][guide.id] = guide_editing.BY_ID[guide.id].version
    shown, sent, evidence = await replay(sessions, actor.user_id, turn)
    assert shown and "Open Security." in sent
    assert evidence.guides == turn.evidence["guides"]

    # The text changed: still readable, but the model searches again.
    await save(revision=0)
    shown, sent, evidence = await replay(sessions, actor.user_id, turn)
    assert shown and "Open Security." not in sent and not evidence.guides

    await save(revision=1, on=False)
    shown, _, _ = await replay(sessions, actor.user_id, turn)
    assert not shown
