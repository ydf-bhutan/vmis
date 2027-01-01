"""Run the document reader in its own process, with limits."""

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from app.modules.knowledge.constants import CORRECTION, MARKDOWN, PDF, WORD

READER_KINDS = {
    MARKDOWN: "markdown",
    CORRECTION: "correction",
    WORD: "word",
    PDF: "pdf",
}
MODULE = "app.modules.knowledge.readers"
ROOT = Path(__file__).resolve().parents[4]
TIMEOUT_SECONDS = 1200
MEMORY_MEGABYTES = 1024
# What Python and its libraries need to start. Settings and credentials stay out.
KEPT_VARIABLES = {
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "TEMP",
    "TMP",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "LD_LIBRARY_PATH",
}


class ReaderFailed(Exception):
    """A file that cannot be read. The code selects a message on the page."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


async def read_document(
    mime_type: str, title: str, content: bytes, *, timeout: float = TIMEOUT_SECONDS
) -> dict[str, Any]:
    kind = READER_KINDS.get(mime_type)
    if kind is None:
        raise ReaderFailed("UNSUPPORTED_FILE")
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        MODULE,
        kind,
        title,
        str(MEMORY_MEGABYTES),
        cwd=ROOT,
        env={
            **{k: v for k, v in os.environ.items() if k.upper() in KEPT_VARIABLES},
            "PYTHONUTF8": "1",
        },
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(timeout):
            output, _ = await process.communicate(content)
    except TimeoutError:
        raise ReaderFailed("TOO_SLOW") from None
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode != 0:
        # Killed by its memory limit, or crashed on a damaged file.
        raise ReaderFailed("DAMAGED_FILE")
    result = json.loads(output)
    if "error" in result:
        raise ReaderFailed(result["error"])
    return result
