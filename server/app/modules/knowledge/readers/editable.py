"""Turn stored sections back into text that a person can correct.

`read_correction` reads the result again into the same headings, words, tables and
pages. Characters that only look like Markdown are escaped, so that a line such as
"# 4 was repaired" does not become a heading.
"""

import re
from collections.abc import Iterable
from typing import NamedTuple

from app.modules.knowledge.constants import CONTENTS
from app.modules.knowledge.readers.markdown import (
    ESCAPED,
    ESCAPED_IN_TABLE,
    FENCE,
    HEADING,
    MARKS,
    SEPARATOR,
    UNDERLINE,
)


class StoredText(NamedTuple):
    headings: list[str]
    content: str
    page_start: int | None
    page_end: int | None


CLOSING_MARKS = re.compile(r"\s(#+)$")


def to_markdown(sections: Iterable[StoredText]) -> str:
    parts: list[str] = []
    path: list[str] = []
    pages: tuple[int, int] | None = None
    for section in sections:
        if section.headings == [CONTENTS]:
            # Made from the headings again when the text is read.
            continue
        if section.page_start is not None:
            found = (section.page_start, section.page_end or section.page_start)
            if found != pages:
                pages = found
                parts.append(_marker(*found))
        # A heading without text of its own is stored with itself as its text.
        bare = bool(section.headings) and section.content == section.headings[-1]
        shared = 0
        for old, new in zip(path, section.headings, strict=False):
            if old != new:
                break
            shared += 1
        if shared == len(section.headings) and (bare or len(path) > shared):
            shared -= 1
        for depth, heading in enumerate(section.headings):
            if depth >= shared:
                parts.append(f"{'#' * (depth + 1)} {_heading(heading)}")
        path = section.headings
        if not bare:
            parts.extend(_block(block) for block in section.content.split("\n\n"))
    return "\n\n".join(parts)


def _marker(first: int, last: int) -> str:
    pages = f"page {first}" if first == last else f"pages {first}-{last}"
    return f"<!-- {pages} -->"


def _heading(text: str) -> str:
    text = _plain(text)
    if MARKS.match(text):
        text = f"\\{text}"
    return CLOSING_MARKS.sub(lambda match: f" \\{match[1]}", text)


def _block(text: str) -> str:
    lines = text.split("\n")
    if text.startswith("|") and len(lines) > 1 and SEPARATOR.match(lines[1]):
        return "\n".join(
            # An escaped border is already how the table is stored.
            _inline(ESCAPED_IN_TABLE.sub(lambda match: f"\\{match[0]}", line))
            for line in lines
        )
    return "\n".join(_line(line) for line in lines)


def _line(line: str) -> str:
    line = _plain(line)
    if (
        HEADING.match(line)
        or FENCE.match(line)
        or UNDERLINE.match(line)
        or ("|" in line and SEPARATOR.match(line))
    ):
        return f"\\{line}"
    return line


def _plain(text: str) -> str:
    return _inline(ESCAPED.sub(lambda match: f"\\{match[0]}", text))


def _inline(text: str) -> str:
    return text.replace("<!--", "\\<!--").replace("![", "\\![")
