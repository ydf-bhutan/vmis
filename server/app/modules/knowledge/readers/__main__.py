"""Child process: one file on standard input, its sections on standard output.

Started without the application's environment. If a file makes a reader hang, crash
or use too much memory, only this process is lost.
"""

import json
import sys
from collections.abc import Callable
from dataclasses import asdict

from app.modules.knowledge.readers.blocks import ReadError, ReadResult
from app.modules.knowledge.readers.markdown import read_correction, read_markdown
from app.modules.knowledge.readers.sections import build_sections
from app.modules.knowledge.readers.word import read_word


def _pdf(content: bytes) -> ReadResult:
    # Loaded only when needed: its libraries are the heaviest.
    from app.modules.knowledge.readers.pdf import read_pdf

    return read_pdf(content)


READERS: dict[str, Callable[[bytes], ReadResult]] = {
    "markdown": read_markdown,
    "correction": read_correction,
    "word": read_word,
    "pdf": _pdf,
}
MAX_SECTIONS = 5000


def limit_memory(megabytes: int) -> None:
    if sys.platform != "win32":
        import resource

        size = megabytes * 1024**2
        resource.setrlimit(resource.RLIMIT_AS, (size, size))


def read(kind: str, title: str, content: bytes) -> dict:
    result: ReadResult = READERS[kind](content)
    sections = build_sections(title, result.blocks, join_titles=kind != "correction")
    if not sections:
        raise ReadError("NO_TEXT")
    if len(sections) > MAX_SECTIONS:
        raise ReadError("TOO_LARGE")
    return {
        "sections": [asdict(section) for section in sections],
        "warnings": result.warnings,
        "page_count": result.page_count,
    }


def main() -> None:
    kind, title, megabytes = sys.argv[1:4]
    limit_memory(int(megabytes))
    try:
        output = read(kind, title, sys.stdin.buffer.read())
    except ReadError as error:
        output = {"error": error.code}
    except (MemoryError, RecursionError):
        output = {"error": "TOO_LARGE"}
    sys.stdout.buffer.write(json.dumps(output).encode())


if __name__ == "__main__":
    main()
