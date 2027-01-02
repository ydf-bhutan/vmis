"""Read Markdown and plain text files, articles and text corrected on the page."""

import re

from app.modules.knowledge.readers.blocks import Block, ReadError, ReadResult, clean

HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
UNDERLINE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
SEPARATOR = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
FRONT_MATTER = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", re.DOTALL)
# Bounded, so that a text full of "![" cannot keep the reader busy.
IMAGE = re.compile(
    r"(?<!\\)!\[([^\[\]]{0,1000})\]"
    r"\([^()\n]{0,2000}(?:\([^()\n]{0,200}\)[^()\n]{0,200})?\)"
)
# Where the text that follows comes from, in a corrected document.
PAGE = re.compile(r"<!-- pages? (\d{1,4})(?:-(\d{1,4}))? -->")
# A mark someone wrote as an ordinary character, such as "\*".
ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")
# In a table, "\|" has to stay: it is not a border.
ESCAPED_IN_TABLE = re.compile(r"\\([!-/:-@\[-`{}~])")
# Bold or italic marks around a whole heading.
MARKS = re.compile(r"^(\*\*|__|\*|_)(.+)\1$")


def page_range(line: str) -> tuple[int, int] | None:
    """The pages of a marker such as "<!-- pages 3-5 -->" on its own line."""
    match = PAGE.fullmatch(line.strip())
    if not match:
        return None
    first, last = int(match[1]), int(match[2] or match[1])
    return min(first, last), max(first, last)


def read_correction(content: bytes) -> ReadResult:
    """Text made by `editable.to_markdown`, with its page markers."""
    return read_markdown(content, pages=True)


def read_markdown(content: bytes, *, pages: bool = False) -> ReadResult:
    try:
        source = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ReadError("UNREADABLE_TEXT") from None
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    source = _without_comments(FRONT_MATTER.sub("", source), keep_pages=pages)
    result = ReadResult([])
    if IMAGE.search(source):
        result.warnings["IMAGES_SKIPPED"] = []
        source = IMAGE.sub(r"\1", source)
    lines = source.split("\n")
    paragraph: list[str] = []
    page: int | None = None
    last_page: int | None = None

    def flush(*, literal: bool = False) -> None:
        text = clean("\n".join(paragraph))
        paragraph.clear()
        if text and not literal:
            text = ESCAPED.sub(r"\1", text)
        if text:
            result.blocks.append(Block("text", text, page=page, last_page=last_page))

    index = 0
    while index < len(lines):
        line = lines[index]
        if pages and (found := page_range(line)):
            flush()
            page, last_page = found
            index += 1
            continue
        if fence := FENCE.match(line):
            # A fenced example may contain "#" lines that are not headings.
            end = index + 1
            while end < len(lines) and not lines[end].lstrip().startswith(fence[1]):
                end += 1
            flush()
            paragraph.extend(lines[index + 1 : end])
            flush(literal=True)
            index = end + 1
            continue
        following = lines[index + 1] if index + 1 < len(lines) else ""
        if heading := HEADING.match(line):
            flush()
            _heading(result, heading[2] or "", len(heading[1]))
        elif "|" in line and SEPARATOR.match(following) and "|" in following:
            flush()
            end = index + 2
            while end < len(lines) and "|" in lines[end]:
                end += 1
            rows = [line, *lines[index + 2 : end]]
            result.blocks.append(
                Block("table", _table(rows), page=page, last_page=last_page)
            )
            index = end
            continue
        elif (
            line.strip()
            and not paragraph
            and (underline := UNDERLINE.match(following))
            and not line.lstrip().startswith(("-", "*", ">", "|"))
        ):
            _heading(result, line, 1 if underline[1][0] == "=" else 2)
            index += 2
            continue
        elif line.strip():
            paragraph.append(line)
        else:
            flush()
        index += 1
    flush()
    return result


def _without_comments(source: str, *, keep_pages: bool) -> str:
    kept: list[str] = []
    start = 0
    while (opening := source.find("<!--", start)) >= 0:
        if opening and source[opening - 1] == "\\":
            kept.append(source[start : opening + 4])
            start = opening + 4
            continue
        closing = source.find("-->", opening + 4)
        if closing < 0:
            break
        kept.append(source[start:opening])
        start = closing + 3
        if keep_pages and PAGE.fullmatch(source, opening, start):
            kept.append(source[opening:start])
    return "".join([*kept, source[start:]])


def _heading(result: ReadResult, text: str, level: int) -> None:
    text = clean(text)
    if match := MARKS.match(text):
        text = match[2]
    text = ESCAPED.sub(r"\1", text)
    if text:
        result.blocks.append(Block("heading", text, level))


def _table(rows: list[str]) -> str:
    cells = [
        ESCAPED_IN_TABLE.sub(r"\1", clean(row)).strip().removeprefix("|")
        for row in rows
    ]
    # A last "\|" belongs to the cell, so only a border is taken off.
    cells = [re.sub(r"(?<!\\)\|$", "", row) for row in cells]
    lines = [
        "| " + " | ".join(part.strip() for part in re.split(r"(?<!\\)\|", row)) + " |"
        for row in cells
    ]
    width = len(re.split(r"(?<!\\)\|", cells[0]))
    return "\n".join([lines[0], "|" + " --- |" * width, *lines[1:]])
