"""The reader runs apart from the application, and a bad file only stops itself."""

import asyncio
import sys

import pytest

from app.modules.knowledge.constants import MARKDOWN, PDF, WORD
from app.modules.knowledge.services import reader
from app.modules.knowledge.services.reader import ReaderFailed, read_document
from tests.support.pdf import make_pdf, text
from tests.support.word_files import paragraph, word

pytestmark = pytest.mark.asyncio


async def test_a_file_is_read_in_a_separate_process():
    content = word(paragraph("1. Reports"), paragraph("Due on the 5th — always."))
    result = await read_document(WORD, "Guide – 2027", content)
    assert result["sections"][0]["chunks"] == [
        "Guide – 2027 > 1. Reports\nDue on the 5th — always."
    ]


@pytest.mark.parametrize(
    ("mime", "content", "code"),
    [
        (MARKDOWN, b"***", "NO_TEXT"),
        (WORD, b"not a word file", "DAMAGED_FILE"),
        (PDF, b"%PDF-1.7 broken", "DAMAGED_FILE"),
        ("image/png", b"", "UNSUPPORTED_FILE"),
    ],
)
async def test_problems_have_a_code(mime, content, code):
    with pytest.raises(ReaderFailed) as error:
        await read_document(mime, "Title", content)
    assert error.value.code == code


async def fake_reader(monkeypatch, tmp_path, source):
    package = tmp_path / "fake_reader"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "__main__.py").write_text(source)
    monkeypatch.setattr(reader, "MODULE", "fake_reader")
    monkeypatch.setattr(reader, "ROOT", tmp_path)


async def test_settings_and_credentials_are_not_passed_on(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "secret")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "secret")
    await fake_reader(
        monkeypatch,
        tmp_path,
        "import json, os; print(json.dumps({'names': sorted(os.environ)}))",
    )
    names = {
        name.upper() for name in (await read_document(MARKDOWN, "T", b""))["names"]
    }
    assert not {"DATABASE_URL", "S3_SECRET_ACCESS_KEY"} & names


async def test_a_reader_that_hangs_is_stopped(monkeypatch, tmp_path):
    await fake_reader(monkeypatch, tmp_path, "import time; time.sleep(60)")
    started = asyncio.get_running_loop().time()
    with pytest.raises(ReaderFailed, match="TOO_SLOW"):
        await read_document(MARKDOWN, "T", b"", timeout=1)
    assert asyncio.get_running_loop().time() - started < 10


async def test_a_reader_that_crashes_reports_a_damaged_file(monkeypatch, tmp_path):
    await fake_reader(monkeypatch, tmp_path, "import os; os._exit(9)")
    with pytest.raises(ReaderFailed, match="DAMAGED_FILE"):
        await read_document(MARKDOWN, "T", b"")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no memory limit")
async def test_memory_is_limited(monkeypatch):
    monkeypatch.setattr(reader, "MEMORY_MEGABYTES", 64)
    with pytest.raises(ReaderFailed):
        await read_document(MARKDOWN, "T", b"word " * 20_000_000)


async def test_a_pdf_is_read_in_the_same_process():
    result = await read_document(
        PDF, "Guide", make_pdf([text(60, 60, "Reports are due on the 5th.")])
    )
    assert result["sections"][0]["content"] == "Reports are due on the 5th."
    assert (result["page_count"], result["sections"][0]["page_start"]) == (1, 1)
