"""Read Word files: headings, lists, tables and merged cells."""

import io
import re
import zipfile
from collections.abc import Iterator
from xml.etree.ElementTree import Element

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from app.modules.knowledge.readers.blocks import (
    Block,
    ReadError,
    ReadResult,
    clean,
    heading_level,
    table,
)

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
ALTERNATE = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
PICTURE = "{http://schemas.openxmlformats.org/drawingml/2006/picture}pic"
MAX_PART_BYTES = 40 * 1024**2
# A short bold line works as a title below any numbered or styled heading.
BOLD_LEVEL = 6
SENTENCE_END = (".", ",", ";", ":", "?", "!")


def read_word(content: bytes) -> ReadResult:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            body = _part(archive, "word/document.xml")
            styles = _part(archive, "word/styles.xml", required=False)
    except (zipfile.BadZipFile, KeyError, OSError, RuntimeError, ValueError):
        raise ReadError("DAMAGED_FILE") from None
    except (ElementTree.ParseError, DefusedXmlException):
        raise ReadError("DAMAGED_FILE") from None
    root = body.find(W + "body") if body is not None else None
    if root is None:
        raise ReadError("DAMAGED_FILE")
    levels = _heading_styles(styles)
    result = ReadResult([])
    if next(root.iter(PICTURE), None) is not None:
        result.warnings["IMAGES_SKIPPED"] = []
    _read(root, levels, result)
    return result


def _part(
    archive: zipfile.ZipFile, name: str, *, required: bool = True
) -> Element | None:
    if name not in archive.namelist() and not required:
        return None
    # The stated size limits what is unpacked, so a small file cannot fill memory.
    if archive.getinfo(name).file_size > MAX_PART_BYTES:
        raise ReadError("TOO_LARGE")
    return ElementTree.fromstring(archive.read(name))


def _heading_styles(styles: Element | None) -> dict[str, int]:
    """Style IDs that are headings, including custom styles based on one."""
    if styles is None:
        return {}
    levels: dict[str, int] = {}
    parents: dict[str, str] = {}
    for style in styles.iter(W + "style"):
        identifier = style.get(W + "styleId") or ""
        name = _value(style, "name") or ""
        outline = _value(style, "pPr/" + W + "outlineLvl")
        if match := re.fullmatch(r"heading (\d)", name, re.IGNORECASE):
            levels[identifier] = int(match[1])
        elif name.lower() == "title":
            levels[identifier] = 1
        elif outline and outline.isdigit() and int(outline) < 9:
            levels[identifier] = int(outline) + 1
        elif parent := _value(style, "basedOn"):
            parents[identifier] = parent
    for identifier in parents:
        current, seen = identifier, set[str]()
        while current in parents and current not in seen:
            seen.add(current)
            current = parents[current]
        if current in levels:
            levels[identifier] = levels[current]
    return {key: min(value, 6) for key, value in levels.items()}


def _value(element: Element, path: str) -> str | None:
    found = element.find(W + path)
    return found.get(W + "val") if found is not None else None


def _read(parent: Element, levels: dict[str, int], result: ReadResult) -> None:
    for element in parent:
        if element.tag == W + "p":
            if block := _paragraph(element, levels):
                result.blocks.append(block)
        elif element.tag == W + "tbl":
            result.blocks.extend(_table(element, levels, result))
        elif element.tag in {W + "sdt", W + "sdtContent", W + "ins", W + "smartTag"}:
            # Content controls, such as a cover page, wrap ordinary paragraphs.
            _read(element, levels, result)


def _paragraph(paragraph: Element, levels: dict[str, int]) -> Block | None:
    text = clean(_text(paragraph))
    if not text:
        return None
    properties = paragraph.find(W + "pPr")
    style = _value(properties, "pStyle") if properties is not None else None
    if style in levels:
        return Block("heading", text.replace("\n", " "), levels[style])
    listed = properties is not None and properties.find(W + "numPr") is not None
    bold = _bold(paragraph)
    short = len(text) <= 90 and "\n" not in text
    if short and not listed and (bold or paragraph.find(".//" + W + "tab") is None):
        level = heading_level(text)
        if level:
            return Block("heading", text, level)
    if short and bold and not listed and not text.endswith(SENTENCE_END):
        return Block("heading", text, BOLD_LEVEL)
    return Block("text", f"- {text}" if listed else text)


def _text(element: Element) -> str:
    """Visible text. Deleted changes, field codes and duplicate fallbacks are left out."""
    parts: list[str] = []

    def visit(node: Element) -> None:
        for child in node:
            if child.tag in {ALTERNATE, W + "del", W + "moveFrom", W + "pPr"}:
                continue
            if child.tag == W + "t":
                parts.append(child.text or "")
            elif child.tag == W + "tab":
                parts.append(" ")
            elif child.tag in {W + "br", W + "cr"}:
                parts.append("\n")
            elif child.tag == W + "noBreakHyphen":
                parts.append("-")
            else:
                visit(child)
                if child.tag == W + "p":
                    parts.append("\n")

    visit(element)
    return "".join(parts)


def _bold(paragraph: Element) -> bool:
    runs = [run for run in paragraph.iter(W + "r") if _text(run).strip()]
    return bool(runs) and all(_is_on(run.find(f"{W}rPr/{W}b")) for run in runs)


def _is_on(mark: Element | None) -> bool:
    return mark is not None and mark.get(W + "val", "1") not in {"0", "false", "none"}


def _cells(row: Element) -> Iterator[tuple[Element, int, str | None]]:
    """Each cell with the columns it covers and whether it continues from above."""
    for cell in row.iter(W + "tc"):
        properties = cell.find(W + "tcPr")
        span = 1
        merge: str | None = None
        if properties is not None:
            value = _value(properties, "gridSpan")
            span = min(int(value), 60) if value and value.isdigit() else 1
            mark = properties.find(W + "vMerge")
            if mark is not None:
                merge = mark.get(W + "val", "continue")
        yield cell, max(span, 1), merge


def _table(element: Element, levels: dict[str, int], result: ReadResult) -> list[Block]:
    rows: list[list[str]] = []
    for row in element.findall(W + "tr"):
        values: list[str] = []
        for cell, span, merged in _cells(row):
            text = clean(_text(cell))
            if merged == "continue" and rows and len(values) < len(rows[-1]):
                # A merged cell belongs to every row it covers.
                text = rows[-1][len(values)]
            values.extend([text] * span)
        rows.append(values)
    if len(rows) == 1 or max((len(row) for row in rows), default=0) == 1:
        # One row or column is a layout box, not data.
        inner = ReadResult([])
        for cell in element.iter(W + "tc"):
            _read(cell, levels, inner)
        return inner.blocks
    rendered = table(rows)
    return [Block("table", rendered)] if rendered else []
