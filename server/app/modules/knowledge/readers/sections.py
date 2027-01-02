"""Group blocks under their headings and split them into searchable chunks.

A section is what Vimo reads to answer. A chunk is what a search finds. Both follow
the document's structure, and a table row always keeps its column names.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from app.modules.knowledge.constants import CONTENTS
from app.modules.knowledge.readers.blocks import Block, heading_level

# About 1,000 and 400 tokens.
MAX_SECTION_CHARACTERS = 4000
MAX_CHUNK_CHARACTERS = 1600
MAX_HEADING_CHARACTERS = 200
MIN_HEADINGS_FOR_CONTENTS = 4

SENTENCE = re.compile(r"(?<=[.!?;])\s+")
# Text with the first and last page it is on.
Part = tuple[str, int | None, int | None]


@dataclass
class Section:
    headings: list[str]
    content: str
    page_start: int | None = None
    page_end: int | None = None
    chunks: list[str] = field(default_factory=list)


def build_sections(
    title: str, blocks: list[Block], *, join_titles: bool = True
) -> list[Section]:
    """`join_titles` is off for text a person corrected: its headings are final."""
    sections: list[Section] = []
    path: list[tuple[int, str]] = []
    group: list[Block] = []
    outline: list[str] = []
    # A heading with neither text nor headings below it, such as a list of names.
    bare: str | None = None

    def flush() -> None:
        nonlocal bare
        if group or bare:
            blocks = group or [Block("text", bare or "")]
            sections.extend(_sections([text for _, text in path], blocks))
        group.clear()
        bare = None

    for index, block in enumerate(blocks):
        if not any(character.isalnum() for character in block.text):
            continue
        if block.kind != "heading":
            group.append(block)
            continue
        text = " ".join(block.text.split())[:MAX_HEADING_CHARACTERS]
        second_line = None
        if bare and path and block.level > path[-1][0]:
            bare = None
        elif (
            join_titles
            and bare
            and not group
            and path
            and block.level == path[-1][0]
            and index + 1 < len(blocks)
            and blocks[index + 1].kind != "heading"
            and _continues(block, bare)
        ):
            # A title and its second line, such as "Our goal" above "90 springs".
            second_line, bare = bare, None
        flush()
        path = [item for item in path if item[0] < block.level]
        if second_line:
            text = f"{second_line}: {text}"[:MAX_HEADING_CHARACTERS]
            outline.pop()
        path.append((block.level, text))
        outline.append("  " * (len(path) - 1) + f"- {text}")
        bare = text
    flush()
    if len(outline) >= MIN_HEADINGS_FOR_CONTENTS:
        # Lets Vimo answer "What does this document cover?"
        sections.extend(_sections([CONTENTS], [Block("text", "\n".join(outline))]))
    for section in sections:
        headings = section.headings
        if headings and headings[0].casefold() == title.casefold():
            headings = headings[1:]
        prefix = " > ".join([title, *headings])
        section.chunks = [
            f"{prefix}\n{text}"
            for text in _split(section.content, MAX_CHUNK_CHARACTERS)
        ]
    return sections


def _continues(block: Block, title: str) -> bool:
    return not heading_level(block.text) and len(title) + len(block.text) < 120


def _sections(headings: list[str], blocks: list[Block]) -> Iterator[Section]:
    """One section, or several with the same headings when it is long."""
    parts: list[Part] = [
        (piece, block.page, block.last_page or block.page)
        for block in blocks
        for piece in _split(block.text, MAX_SECTION_CHARACTERS)
    ]
    current: list[Part] = []
    size = 0
    for piece, first, last in parts:
        if current and size + len(piece) > MAX_SECTION_CHARACTERS:
            yield _section(headings, current)
            current, size = [], 0
        current.append((piece, first, last))
        size += len(piece) + 2
    if current:
        yield _section(headings, current)


def _section(headings: list[str], parts: list[Part]) -> Section:
    pages = [page for _, *both in parts for page in both if page is not None]
    content = ""
    for text, *_ in parts:
        if content:
            # List items stay together; paragraphs and tables get their own space.
            listed = text.startswith("- ") and content.rsplit("\n", 1)[-1].startswith(
                "- "
            )
            content += "\n" if listed else "\n\n"
        content += text
    return Section(
        list(headings), content, min(pages, default=None), max(pages, default=None)
    )


def _split(text: str, limit: int) -> list[str]:
    """Split at the largest boundary that fits: paragraphs, rows, lines, sentences."""
    if len(text) <= limit:
        return [text]
    if text.startswith("|"):
        return _split_table(text, limit)
    for separator in ("\n\n", "\n"):
        if separator in text:
            return _join(text.split(separator), separator, limit)
    sentences = SENTENCE.split(text)
    if len(sentences) > 1:
        return _join(sentences, " ", limit)
    return _join(_words(text, limit), " ", limit)


def _join(parts: list[str], separator: str, limit: int) -> list[str]:
    result: list[str] = []
    current = ""
    for part in parts:
        for piece in _split(part, limit):
            if current and len(current) + len(separator) + len(piece) > limit:
                result.append(current)
                current = piece
            else:
                current = f"{current}{separator}{piece}" if current else piece
    if current:
        result.append(current)
    return result


def _words(text: str, limit: int) -> list[str]:
    return [
        word[start : start + limit]
        for word in text.split()
        for start in range(0, len(word), limit)
    ]


def _split_table(text: str, limit: int) -> list[str]:
    """Rows stay whole, and every part repeats the column names."""
    lines = text.split("\n")
    header, rows = lines[:2], lines[2:]
    room = limit - sum(len(line) + 1 for line in header)
    if room < limit // 4 or len(rows) < 2:
        # The table is mostly header, or a single huge row: keep it as plain text.
        plain = " ".join(line.strip("|") for line in [lines[0], *rows])
        return _join(_words(plain, limit), " ", limit)
    result: list[str] = []
    current: list[str] = []
    size = 0
    for row in rows:
        if current and size + len(row) + 1 > room:
            result.append("\n".join([*header, *current]))
            current, size = [], 0
        current.append(row)
        size += len(row) + 1
    result.append("\n".join([*header, *current]))
    return result
