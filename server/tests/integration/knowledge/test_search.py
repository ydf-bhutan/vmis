"""Search returns whole sections, and only what the person may use."""

import uuid

import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.modules.knowledge.models import KnowledgeChunk, KnowledgeDocument
from app.modules.knowledge.services import documents
from app.modules.knowledge.services import search as service
from app.modules.roles.models import Role
from tests.integration.knowledge.test_worker import add, work

pytestmark = pytest.mark.asyncio

LOANS = """# Equipment

## Loans

Projectors can be borrowed for two days. Ask the cluster coordinator first.

## Repairs

Report broken equipment within a week.
"""
FOOD = """# Meals

## Allowance

The lunch allowance is Nu. 250 for each volunteer.
"""


async def publish(sessions, actor, document_id):
    await work(sessions)
    async with sessions() as db:
        version = (await documents.repo.latest_versions(db, [document_id]))[document_id]
        await documents.publish(db, actor, document_id, version.id)


async def find(sessions, question, *, role_ids=None, vector=None):
    async with httpx.AsyncClient() as client:
        return await service.search(
            sessions, get_settings(), client, question, role_ids=role_ids, vector=vector
        )


async def test_words_find_whole_sections_when_meaning_search_is_down(worker):
    sessions, actor = worker
    loans = await add(sessions, actor, LOANS, title="Equipment guide")
    food = await add(sessions, actor, FOOD, title="Meals guide")
    # Nothing is found before an administrator publishes it.
    await work(sessions)
    assert (await find(sessions, "projector")).sections == []
    await publish(sessions, actor, loans)
    await publish(sessions, actor, food)

    result = await find(sessions, "How long can we borrow a projector?")
    assert result.by_meaning is False
    first = result.sections[0]
    assert (first.title, first.headings) == ("Equipment guide", ["Equipment", "Loans"])
    assert "Ask the cluster coordinator first." in first.content
    assert (await find(sessions, "lunch allowance")).sections[0].title == "Meals guide"
    # Only common words, or words that appear nowhere.
    assert (await find(sessions, "what is the")).sections == []
    assert (await find(sessions, "helicopter")).sections == []
    # Search operators in a question are plain text.
    assert (await find(sessions, "projector' & !loan | (")).sections


async def test_a_document_for_one_role_is_hidden_from_others(worker):
    sessions, actor = worker
    async with sessions() as db:
        roles = list(
            await db.scalars(
                select(Role.id).where(
                    Role.code.in_(["DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"])
                )
            )
        )
    allowed, other = roles
    document = await add(sessions, actor, LOANS, access_all=False, role_ids=[allowed])
    await publish(sessions, actor, document)

    assert (await find(sessions, "projector", role_ids={allowed})).sections
    assert (await find(sessions, "projector", role_ids={other})).sections == []
    assert (await find(sessions, "projector", role_ids=set())).sections == []

    async with sessions() as db:
        await documents.archive(db, actor, document)
    assert (await find(sessions, "projector", role_ids={allowed})).sections == []


async def test_an_outdated_meaning_index_reveals_nothing(worker, monkeypatch):
    sessions, actor = worker
    shown = await add(sessions, actor, LOANS, title="Equipment guide")
    hidden = await add(sessions, actor, FOOD, title="Meals guide")
    await publish(sessions, actor, shown)
    await work(sessions)
    async with sessions() as db:
        chunks = {
            document_id: chunk_id
            for chunk_id, document_id in await db.execute(
                select(KnowledgeChunk.id, KnowledgeDocument.id).join(
                    KnowledgeDocument,
                    KnowledgeDocument.published_version_id == KnowledgeChunk.version_id,
                    isouter=True,
                )
            )
            if document_id
        }
        unpublished = await db.scalar(
            select(KnowledgeChunk.id).where(
                KnowledgeChunk.id.not_in(list(chunks.values()))
            )
        )
    assert hidden not in chunks and unpublished

    async def stale(*_args, **_options):
        return [uuid.uuid4(), unpublished, chunks[shown]]

    monkeypatch.setattr(service.vector_index, "search", stale)
    result = await find(sessions, "unrelated words", vector=[1.0])
    assert result.by_meaning is True
    assert {item.title for item in result.sections} == {"Equipment guide"}


async def test_agreement_between_both_rankings_wins():
    first, second, third = sorted(uuid.uuid4() for _ in range(3))
    assert service.fuse([first, second], [second, third])[0] == second
    assert service.fuse([], [third]) == [third]


async def test_one_document_does_not_crowd_out_another():
    def section(document):
        return service.FoundSection(
            uuid.uuid4(), document, document, "", [], "", None, None
        )

    long, other = uuid.uuid4(), uuid.uuid4()
    found = [section(document) for document in (long, long, long, long, other)]
    assert service.spread(found, 4) == [*found[:3], found[4]]
    # Alone, a document may fill every place.
    assert service.spread(found[:4], 4) == found[:4]


async def test_the_outline_lists_sections_in_the_order_of_the_text(worker):
    sessions, actor = worker
    many = "".join(f"## Part {n}\n\nRule {n} is short.\n\n" for n in range(5))
    short = await add(sessions, actor, f"# Rules\n\n{many}", title="Rules")
    await publish(sessions, actor, short)
    async with sessions() as db:
        versions = await service.repo.published_versions(db, None)
        (entries,) = (await service.repo.outlines(db, versions)).values()
        # The list of headings at the end is not part of the text.
        assert [entry.headings[-1] for entry in entries] == [
            f"Part {n}" for n in range(5)
        ]
        assert {entry.characters for entry in entries} == {len("Rule 0 is short.")}
        ids = [entry.id for entry in entries]
        parts = await service.repo.load_sections(db, ids, None)
        assert [part.content for part in parts] == [
            f"Rule {n} is short." for n in range(5)
        ]
