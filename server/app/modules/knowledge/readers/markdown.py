"""Read Markdown and plain text files, and articles written on the page."""

import re

from app.modules.knowledge.readers.blocks import Block, ReadError, ReadResult, clean

HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
UNDERLINE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
SEPARATOR = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
FRONT_MATTER = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", re.DOTALL)
IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
# Bold or italic marks around a whole heading.
MARKS = re.compile(r"^(\*\*|__|\*|_)(.+)\1$")


def read_markdown(content: bytes) -> ReadResult:
    try:
        source = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ReadError("UNREADABLE_TEXT") from None
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    source = COMMENT.sub("", FRONT_MATTER.sub("", source))
    result = ReadResult([])
    if IMAGE.search(source):
        result.warnings["IMAGES_SKIPPED"] = []
        source = IMAGE.sub(r"\1", source)
    lines = source.split("\n")
    paragraph: list[str] = []

    def flush() -> None:
        text = clean("\n".join(paragraph))
        paragraph.clear()
        if text:
            result.blocks.append(Block("text", text))

    index = 0
    while index < len(lines):
        line = lines[index]
        if fence := FENCE.match(line):
            # A fenced example may contain "#" lines that are not headings.
            end = index + 1
            while end < len(lines) and not lines[end].lstrip().startswith(fence[1]):
                end += 1
            flush()
            paragraph.extend(lines[index + 1 : end])
            flush()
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
            result.blocks.append(Block("table", _table(rows)))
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


def _heading(result: ReadResult, text: str, level: int) -> None:
    text = clean(text)
    if match := MARKS.match(text):
        text = match[2]
    if text:
        result.blocks.append(Block("heading", text, level))


def _table(rows: list[str]) -> str:
    cells = [clean(row).strip().removeprefix("|").removesuffix("|") for row in rows]
    lines = [
        "| " + " | ".join(part.strip() for part in re.split(r"(?<!\\)\|", row)) + " |"
        for row in cells
    ]
    width = len(re.split(r"(?<!\\)\|", cells[0]))
    return "\n".join([lines[0], "|" + " --- |" * width, *lines[1:]])
