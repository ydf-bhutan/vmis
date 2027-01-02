"""What every reader produces, whatever the file type."""

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Literal

# Raise this when reading changes enough that stored documents should be read again,
# then run app.scripts.reread_knowledge.
# 2: columns, picture text, sideways pages and drawn bullets in PDF files.
READER_VERSION = 2


class ReadError(Exception):
    """The file cannot be used. The code selects a message on the page."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class Block:
    kind: Literal["heading", "text", "table"]
    # A table is Markdown rows, with its header and separator first.
    text: str
    level: int = 0
    page: int | None = None
    # Set when a table continues on later pages.
    last_page: int | None = None


@dataclass
class ReadResult:
    blocks: list[Block]
    # Warning code to the pages it concerns; empty when pages are unknown.
    warnings: dict[str, list[int]] = field(default_factory=dict)
    page_count: int | None = None


SPACES = re.compile(r"[ \t\u00a0\u2000-\u200a\u202f\u3000]+")
INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")


def clean(text: str) -> str:
    """One readable line: ligatures split, invisible characters and extra spaces gone."""
    text = INVISIBLE.sub("", unicodedata.normalize("NFC", text))
    for ligature, letters in LIGATURES.items():
        text = text.replace(ligature, letters)
    text = "".join(
        character
        if character == "\n" or unicodedata.category(character) != "Cc"
        else " "
        for character in text
    )
    return "\n".join(SPACES.sub(" ", line).strip() for line in text.split("\n")).strip()


LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
}


def table(rows: list[list[str]]) -> str | None:
    """Rows as a Markdown table, or None when it holds nothing."""
    rows = [
        [clean(cell).replace("\n", " ").replace("|", "\\|") for cell in row]
        for row in rows
    ]
    rows = [row for row in rows if any(row)]
    if not rows:
        return None
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    kept = [column for column in range(width) if any(row[column] for row in rows)]
    lines = ["| " + " | ".join(row[column] for column in kept) + " |" for row in rows]
    return "\n".join([lines[0], "|" + " --- |" * len(kept), *lines[1:]])


# "3. Reporting", "4.2 Tools", "7.Opportunities" and "Part 2: Joining", not "24 hours".
NUMBERED = re.compile(
    r"^(?:(?:part|section|chapter|annex(?:ure)?)\s+)?"
    r"(?:(\d+(?:\.\d+)*)[.):]\s*|(\d+(?:\.\d+)+)\s+)[^\W\d]",
    re.IGNORECASE,
)


def heading_level(line: str) -> int | None:
    """The level of a numbered title such as "3. Reporting" or "4.2 Tools"."""
    match = NUMBERED.match(line)
    if not match or len(line) > 90 or line.endswith((".", ";", ",")):
        return None
    return min(1 + (match[1] or match[2]).count("."), 6)
