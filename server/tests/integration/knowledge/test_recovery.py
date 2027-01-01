"""The Knowledge Base recovers after Qdrant loses its data, and reports stuck work."""

import json
import logging
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select, update

from app.modules.knowledge.models import KnowledgeJob, KnowledgeVersion
from app.modules.knowledge.readers.blocks import READER_VERSION
from app.modules.knowledge.services import indexing, jobs, vector_index
from app.scripts.rebuild_knowledge_index import request_rebuild
from app.scripts.reread_knowledge import request_reread
from tests.integration.knowledge.test_worker import add, publish, state, work

pytestmark = pytest.mark.asyncio


class Qdrant:
    """Only the calls the index uses. ``points`` is what a lost volume takes away."""

    def __init__(self):
        self.points, self.exists, self.down = {}, False, False

    async def __call__(self, _client, _settings, method, path, *, body=None):
        if self.down:
            raise vector_index.QdrantUnavailable("down")
        result: object = {}
        if path == vector_index.PATH:
            if method == "PUT":
                self.exists = True
            elif not self.exists:
                return self._reply(404, {})
            result = {"payload_schema": {}}
        elif path.startswith(f"{vector_index.PATH}/points?"):
            for point in body["points"]:
                self.points[point["id"]] = point["payload"]["document_id"]
        elif "/points/delete" in path:
            document = body["filter"]["must"][0]["match"]["value"]
            keep = body["filter"].get("must_not", [{"has_id": []}])[0]["has_id"]
            self.points = {
                key: value
                for key, value in self.points.items()
                if value != document or key in keep
            }
        return self._reply(200, result)

    @staticmethod
    def _reply(status, result):
        return httpx.Response(
            status,
            content=json.dumps({"result": result}),
            request=httpx.Request("GET", "http://qdrant.test"),
        )


@pytest.fixture
def qdrant(monkeypatch):
    service = Qdrant()

    async def embed(_client, _settings, texts, *, query):
        return [[1.0]] * len(texts)

    monkeypatch.setattr(vector_index, "request", service)
    monkeypatch.setattr(indexing, "embed", embed)
    return service


async def run_due(sessions):
    """Run what waits, without waiting for its next attempt."""
    async with sessions() as db:
        await db.execute(
            update(KnowledgeJob)
            .where(KnowledgeJob.status == "PENDING")
            .values(next_attempt_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        await db.commit()
    await work(sessions)


async def published(sessions, actor):
    document_id = await add(sessions, actor)
    await work(sessions)
    version = (await state(sessions, document_id)).version
    await publish(sessions, actor, document_id, version.id)
    return document_id


async def test_a_lost_index_is_rebuilt_from_the_database(worker, qdrant, monkeypatch):
    sessions, actor = worker
    await published(sessions, actor)
    await run_due(sessions)
    before = dict(qdrant.points)
    assert before

    qdrant.points, qdrant.exists = {}, False
    # The stored vectors are used again, so this needs no embedding service.
    monkeypatch.setattr(indexing, "embed", None)
    assert await request_rebuild(sessions) == 1
    await run_due(sessions)
    assert qdrant.points == before


async def test_indexing_waits_for_qdrant_and_then_finishes(worker, qdrant):
    sessions, actor = worker
    qdrant.down = True
    document_id = await published(sessions, actor)
    await run_due(sessions)
    job = (await state(sessions, document_id)).jobs["INDEX"]
    assert (job.status, job.last_error) == ("PENDING", "INDEX_UNAVAILABLE")

    qdrant.down = False
    await run_due(sessions)
    assert (await state(sessions, document_id)).jobs["INDEX"].status == "DONE"
    assert qdrant.points


async def test_stuck_work_is_reported(worker, monkeypatch, caplog):
    sessions, actor = worker
    await add(sessions, actor)

    async def report():
        monkeypatch.setattr(jobs, "_next_backlog_check", 0.0)
        return await jobs.report_backlog(sessions)

    async def change(**values):
        async with sessions() as db:
            await db.execute(update(KnowledgeJob).values(**values))
            await db.commit()

    assert await report() == 0
    now = datetime.now(UTC)
    await change(next_attempt_at=now - timedelta(hours=1))
    with caplog.at_level(logging.WARNING, logger="vmis.knowledge"):
        assert await report() == 1
    assert "knowledge_backlog stuck_jobs=1" in caplog.text
    assert await jobs.report_backlog(sessions) == 0, "checked again too soon"
    await change(next_attempt_at=now, attempts=jobs.BACKLOG_ATTEMPTS)
    assert await report() == 1


async def test_documents_of_an_older_reader_are_read_again(worker, qdrant):
    sessions, actor = worker
    document_id = await add(sessions, actor, "# Loans\n\nReturn tools on Friday.\n")
    await work(sessions)
    version = (await state(sessions, document_id)).version
    await publish(sessions, actor, document_id, version.id)
    await run_due(sessions)
    # Everything was read by the current reader, so there is nothing to do.
    assert await request_reread(sessions) == 0
    async with sessions() as db:
        await db.execute(update(KnowledgeVersion).values(reader_version=1))
        await db.commit()
    assert await request_reread(sessions) == 1
    await run_due(sessions)
    async with sessions() as db:
        versions = list(await db.scalars(select(KnowledgeVersion)))
    assert [version.reader_version for version in versions] == [READER_VERSION]
    assert await request_reread(sessions) == 0
