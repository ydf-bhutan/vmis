"""Background work survives crashes, repeats and changes made while it runs."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select, update

from app.core.config import get_settings
from app.integrations.object_storage.exceptions import ObjectStorageUnavailable
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.services.files import FileService
from app.modules.knowledge.constants import JobKind
from app.modules.knowledge.models import (
    KnowledgeChunk,
    KnowledgeJob,
    KnowledgeSection,
    KnowledgeVersion,
)
from app.modules.knowledge.repositories.jobs import request_processing
from app.modules.knowledge.schemas.document import (
    DocumentCreate,
    DocumentUpdate,
    VersionCreate,
)
from app.modules.knowledge.services import documents, jobs, processing
from app.modules.knowledge.services.reader import ReaderFailed
from app.modules.knowledge.services.worker import run_job
from tests.support.fake_object_storage import FakeObjectStorage

pytestmark = pytest.mark.asyncio

TEXT = """# Handbook

## Reports

Monthly reports are due on the 5th.

## Loans

| Item | Days |
| --- | --- |
| Projector | 2 |
"""


class Broker:
    def __init__(self, *, down=False):
        self.sent, self.down = [], down

    def send_task(self, name, *, args, queue, expires):
        if self.down:
            raise ConnectionError
        assert queue.endswith(".knowledge")
        self.sent.append((uuid.UUID(args[0]), uuid.UUID(args[1])))


def files(db, storage=None):
    return FileService(db, get_settings(), storage or FakeObjectStorage())


async def add(sessions, actor, text=TEXT, **changes):
    data = {"title": "Handbook", "category": "PROCEDURES", "content": text, **changes}
    async with sessions() as db:
        return await documents.create(files(db), actor, DocumentCreate(**data))


async def publish_jobs(sessions, broker=None):
    broker = broker or Broker()
    await jobs.publish_jobs(sessions, get_settings(), broker)
    return broker.sent


async def work(sessions, storage=None):
    """Run every job that is due, once."""
    for job_id, token in await publish_jobs(sessions):
        await run_job(
            sessions, get_settings(), storage or FakeObjectStorage(), job_id, token
        )


async def state(sessions, document_id):
    async with sessions() as db:
        version = await db.scalar(
            select(KnowledgeVersion)
            .where(KnowledgeVersion.document_id == document_id)
            .order_by(KnowledgeVersion.number.desc())
            .limit(1)
        )
        rows = {
            row.kind: row
            for row in await db.scalars(
                select(KnowledgeJob).where(KnowledgeJob.document_id == document_id)
            )
        }
        chunks = list(
            await db.scalars(
                select(KnowledgeChunk)
                .where(KnowledgeChunk.version_id == (version.id if version else None))
                .order_by(KnowledgeChunk.position)
            )
        )
        return SimpleNamespace(version=version, jobs=rows, chunks=chunks)


async def publish(sessions, actor, document_id, version_id):
    async with sessions() as db:
        await documents.publish(db, actor, document_id, version_id)


async def test_a_document_is_read_split_and_searchable(worker):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    await work(sessions)
    now = await state(sessions, document_id)
    assert now.version.status == "READY" and now.version.reader_version
    assert now.jobs["PROCESS"].status == "DONE"
    assert [chunk.content for chunk in now.chunks] == [
        "Handbook > Reports\nMonthly reports are due on the 5th.",
        "Handbook > Loans\n| Item | Days |\n| --- | --- |\n| Projector | 2 |",
    ]
    assert all(chunk.word_count > 3 for chunk in now.chunks)
    async with sessions() as db:
        found = await db.scalar(
            select(func.count(KnowledgeChunk.id)).where(
                KnowledgeChunk.search.op("@@")(func.to_tsquery("english", "projectors"))
            )
        )
    assert found == 1


async def test_a_crashed_worker_is_replaced_and_repeats_leave_no_copies(worker):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    [(job_id, token)] = await publish_jobs(sessions)
    async with sessions() as db:
        assert await jobs.claim(db, job_id, token)
    # The first worker disappears here. Nothing is due until its lease ends.
    assert await publish_jobs(sessions) == []
    async with sessions() as db:
        await db.execute(
            update(KnowledgeJob).values(
                lease_until=datetime.now(UTC) - timedelta(seconds=1)
            )
        )
        await db.commit()
    await work(sessions)
    first = await state(sessions, document_id)
    assert first.version.status == "READY" and first.jobs["PROCESS"].attempts == 2
    # The first worker comes back late: its lease is gone, so nothing happens.
    await run_job(sessions, get_settings(), FakeObjectStorage(), job_id, token)
    # Reading again replaces the text instead of adding to it.
    async with sessions() as db:
        from app.modules.knowledge.repositories import jobs as requests

        await requests.request_processing(db, document_id, first.version.id)
        await db.commit()
    await work(sessions)
    again = await state(sessions, document_id)
    assert [item.content for item in again.chunks] == [
        item.content for item in first.chunks
    ]
    async with sessions() as db:
        assert await db.scalar(select(func.count(KnowledgeSection.id))) == 2


async def test_only_one_of_two_schedulers_hands_out_a_job(worker):
    sessions, actor = worker
    for number in range(4):
        await add(sessions, actor, TEXT + f"\nCopy {number}.\n")
    first, second = await asyncio.gather(publish_jobs(sessions), publish_jobs(sessions))
    ids = [job_id for job_id, _ in first + second]
    assert len(ids) == len(set(ids)) == 4


async def test_a_job_returns_to_the_queue_when_the_broker_is_down(worker):
    sessions, actor = worker
    await add(sessions, actor)
    assert await publish_jobs(sessions, Broker(down=True)) == []
    assert len(await publish_jobs(sessions)) == 1


async def test_a_rename_during_reading_wins(worker, monkeypatch):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    original = processing.read_document

    async def rename_first(mime, title, content):
        result = await original(mime, title, content)
        async with sessions() as db:
            await documents.update(
                db,
                actor,
                document_id,
                DocumentUpdate(title="New name", category="PROCEDURES"),
            )
        return result

    monkeypatch.setattr(processing, "read_document", rename_first)
    await work(sessions)
    now = await state(sessions, document_id)
    # The outdated result was not saved, and the newer request is still waiting.
    assert now.version.status == "PROCESSING" and now.chunks == []
    assert now.jobs["PROCESS"].status == "PENDING"
    monkeypatch.setattr(processing, "read_document", original)
    await work(sessions)
    now = await state(sessions, document_id)
    assert now.chunks[0].content.startswith("New name > ")


async def test_a_delete_during_reading_leaves_nothing(worker, monkeypatch):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    original = processing.read_document

    async def delete_first(mime, title, content):
        async with sessions() as db:
            await documents.remove(files(db), actor, document_id)
        return await original(mime, title, content)

    monkeypatch.setattr(processing, "read_document", delete_first)
    await work(sessions)
    async with sessions() as db:
        assert await db.scalar(select(func.count(KnowledgeVersion.id))) == 0
        assert await db.scalar(select(func.count(KnowledgeSection.id))) == 0
        assert await db.scalar(select(func.count(KnowledgeChunk.id))) == 0
        kinds = list(await db.scalars(select(KnowledgeJob.kind)))
    assert kinds == [JobKind.INDEX]


@pytest.mark.parametrize(("text", "code"), [("— *** — *** — *** — *** —", "NO_TEXT")])
async def test_a_file_without_text_needs_attention(worker, text, code):
    sessions, actor = worker
    document_id = await add(sessions, actor, text)
    await work(sessions)
    now = await state(sessions, document_id)
    assert (now.version.status, now.version.error_code) == ("FAILED", code)
    assert now.jobs["PROCESS"].status == "FAILED"
    # It is not tried again by itself.
    assert await publish_jobs(sessions) == []


async def test_a_readable_version_survives_a_later_reading_problem(worker, monkeypatch):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    await work(sessions)

    async def broken(*args):
        raise ReaderFailed("DAMAGED_FILE")

    monkeypatch.setattr(processing, "read_document", broken)
    async with sessions() as db:
        await documents.update(
            db, actor, document_id, DocumentUpdate(title="Renamed", category="ABOUT")
        )
    await work(sessions)
    now = await state(sessions, document_id)
    assert now.version.status == "READY" and len(now.chunks) == 2


async def test_a_file_that_kills_the_worker_is_given_up(worker):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    async with sessions() as db:
        await db.execute(update(KnowledgeJob).values(attempts=5))
        await db.commit()
    await work(sessions)
    now = await state(sessions, document_id)
    assert now.version.error_code == "REPEATED_FAILURE"


async def test_a_file_is_checked_against_its_checksum_and_storage_is_retried(worker):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    content = b"# From a file\n\nThe text in the uploaded file.\n"
    storage = FakeObjectStorage()
    storage.put("private", "key", content, "text/markdown", {})
    info = await storage.head_object("private", "key")
    import hashlib

    async with sessions() as db:
        file = File(
            bucket="private",
            object_key="key",
            original_filename="file.md",
            mime_type="text/markdown",
            detected_mime_type="text/markdown",
            size_bytes=len(content),
            etag=info.etag,
            status=FileStatus.READY,
            purpose="KNOWLEDGE_DOCUMENT",
            is_temporary=False,
            verified_at=datetime.now(UTC),
        )
        db.add(file)
        await db.flush()
        version = await db.scalar(
            select(KnowledgeVersion).where(KnowledgeVersion.document_id == document_id)
        )
        version.file_id, version.source_text = file.id, None
        version.checksum_sha256 = hashlib.sha256(content).hexdigest()
        await db.commit()
    try:
        storage.available = False
        with pytest.raises(ObjectStorageUnavailable):
            await storage.head_object("private", "key")
        await work(sessions, storage)
        now = await state(sessions, document_id)
        assert now.version.status == "PROCESSING"
        assert now.jobs["PROCESS"].last_error == "STORAGE_UNAVAILABLE"
        assert now.jobs["PROCESS"].next_attempt_at > datetime.now(UTC)

        storage.available = True
        async with sessions() as db:
            await db.execute(update(KnowledgeJob).values(next_attempt_at=func.now()))
            await db.execute(update(KnowledgeVersion).values(checksum_sha256="0" * 64))
            await db.commit()
        await work(sessions, storage)
        now = await state(sessions, document_id)
        assert now.version.error_code == "FILE_CHANGED"
    finally:
        async with sessions() as db:
            await documents.remove(files(db), actor, document_id)
            row = await db.get(File, file.id)
            assert row.status == FileStatus.DELETED
            await db.delete(row)
            await db.commit()


async def test_an_unchanged_page_is_not_embedded_again(worker):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    await work(sessions)
    async with sessions() as db:
        await db.execute(
            update(KnowledgeChunk).values(embedding=[0.5, 0.25], embedding_model="m")
        )
        await db.commit()
        await documents.replace(
            files(db),
            actor,
            document_id,
            VersionCreate(content=TEXT.replace("Projector | 2", "Projector | 3")),
        )
    await work(sessions)
    now = await state(sessions, document_id)
    assert now.version.number == 2
    assert [chunk.embedding for chunk in now.chunks] == [[0.5, 0.25], None]


async def test_a_correction_keeps_its_pages_and_unchanged_meaning(worker):
    sessions, actor = worker
    document_id = await add(sessions, actor)
    await work(sessions)
    async with sessions() as db:
        await db.execute(
            update(KnowledgeChunk).values(embedding=[0.5, 0.25], embedding_model="m")
        )
        first = (await state(sessions, document_id)).version.id
        db.add(
            KnowledgeVersion(
                document_id=document_id,
                number=2,
                source_text=(
                    "<!-- page 3 -->\n\n# Handbook\n\n## Reports\n\n"
                    "Monthly reports are due on the 5th.\n\n"
                    "<!-- pages 4-5 -->\n\n## Loans\n\nEscaped \\*mark."
                ),
                checksum_sha256="1" * 64,
                original_version_id=first,
            )
        )
        await db.flush()
        second = await db.scalar(
            select(KnowledgeVersion.id).where(KnowledgeVersion.number == 2)
        )
        await request_processing(db, document_id, second)
        await db.commit()
    await work(sessions)
    now = await state(sessions, document_id)
    assert now.version.number == 2 and now.version.status == "READY"
    assert [chunk.embedding for chunk in now.chunks] == [[0.5, 0.25], None]
    async with sessions() as db:
        rows = list(
            await db.scalars(
                select(KnowledgeSection)
                .where(KnowledgeSection.version_id == second)
                .order_by(KnowledgeSection.position)
            )
        )
    assert [(row.content, row.page_start, row.page_end) for row in rows] == [
        ("Monthly reports are due on the 5th.", 3, 3),
        ("Escaped *mark.", 4, 5),
    ]


async def test_a_long_job_keeps_its_lease_and_stops_when_it_is_taken(
    worker, monkeypatch
):
    sessions, actor = worker
    await add(sessions, actor)
    [(job_id, token)] = await publish_jobs(sessions)
    monkeypatch.setattr(jobs, "RENEW_SECONDS", 0.05)
    async with sessions() as db:
        job = await jobs.claim(db, job_id, token)
        await db.execute(update(KnowledgeJob).values(lease_until=datetime.now(UTC)))
        await db.commit()
    async with jobs.held(sessions, job):
        await asyncio.sleep(0.3)
    async with sessions() as db:
        assert await db.scalar(select(KnowledgeJob.lease_until)) > datetime.now(
            UTC
        ) + timedelta(seconds=60)
        await db.execute(update(KnowledgeJob).values(lease_token=uuid.uuid4()))
        await db.commit()
    with pytest.raises(jobs.LeaseLost):
        async with jobs.held(sessions, job):
            await asyncio.sleep(5)
    # An ordinary cancellation, such as a shutdown, is not mistaken for that.
    async with sessions() as db:
        await db.execute(update(KnowledgeJob).values(lease_token=token))
        await db.commit()

    async def held():
        async with jobs.held(sessions, job):
            await asyncio.sleep(5)

    task = asyncio.create_task(held())
    await asyncio.sleep(0.1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
