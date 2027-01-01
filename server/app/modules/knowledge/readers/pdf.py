"""Read PDF files: text, tables with and without lines, and scanned pages."""

import io
import itertools
import re
from collections import Counter
from collections.abc import Sequence
from typing import Any

import pdfplumber
import pypdfium2
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException

from app.modules.knowledge.readers.blocks import (
    Block,
    ReadError,
    ReadResult,
    clean,
    table,
)
from app.modules.knowledge.readers.page_layout import (
    Line,
    Style,
    Table,
    Word,
    group_lines,
    promote_titles,
    read_lines,
)
from app.modules.knowledge.readers.scans import (
    ScanUnreadable,
    read_scan,
    scale_for,
)

MAX_PAGES = 300
# A page with fewer letters than this, and a picture, is a scan.
MIN_LETTERS = 40
SCAN_COVER = 0.25
PICTURE_COVER = 0.08
MARGIN = 0.12
BOLD = re.compile(r"bold|black|heavy|demi", re.IGNORECASE)
PAGE_NUMBER = re.compile(
    r"^\W*(?:page\s*)?(?:\d{1,4}|[ivxl]{1,6})(?:\s*(?:of|/)\s*\d{1,4})?\W*$",
    re.IGNORECASE,
)
# Characters a PDF cannot name: missing, private or replaced.
BROKEN = re.compile(r"\(cid:\d+\)|[\ue000-\uf8ff\ufffd]")

Box = tuple[float, float, float, float]


def read_pdf(content: bytes) -> ReadResult:
    try:
        with pdfplumber.open(io.BytesIO(content)) as document:
            count = len(document.pages)
            if count > MAX_PAGES:
                raise ReadError("TOO_LARGE")
            return _Reader(content).read(document.pages)
    except PDFPasswordIncorrect:
        raise ReadError("PASSWORD_PROTECTED") from None
    except PdfminerException as error:
        locked = any(isinstance(item, PDFPasswordIncorrect) for item in error.args)
        raise ReadError("PASSWORD_PROTECTED" if locked else "DAMAGED_FILE") from None
    except (ReadError, MemoryError, RecursionError):
        raise
    except Exception:  # noqa: BLE001 - PDF libraries raise many kinds for a bad file.
        raise ReadError("DAMAGED_FILE") from None


class _Reader:
    def __init__(self, content: bytes):
        self.content = content
        self.warnings: dict[str, list[int]] = {}
        self.scanned: set[int] = set()

    def read(self, pages: Sequence[Page]) -> ReadResult:
        words: list[list[Word]] = []
        grids: list[list[_Grid]] = []
        sizes = []
        for number, page in enumerate(pages, start=1):
            found, tables = self._page(page, number)
            words.append(found)
            grids.append(tables)
            sizes.append((float(page.bbox[1]), float(page.height)))
            page.close()
        lines = _without_margins(
            [group_lines(items) for items in words], sizes, self.scanned
        )
        style = Style.of([line for page_lines in lines for line in page_lines])
        parts: list[Block | Table] = []
        for number, (page_lines, tables) in enumerate(
            zip(lines, grids, strict=True), start=1
        ):
            parts.extend(self._arrange(page_lines, tables, style, number))
        blocks = _blocks(_join_tables(parts))
        if not blocks and "UNREADABLE_PAGES" in self.warnings:
            raise ReadError("UNREADABLE_SCAN")
        return ReadResult(blocks, self.warnings, len(pages))

    def _warn(self, code: str, page: int) -> None:
        pages = self.warnings.setdefault(code, [])
        if page not in pages:
            pages.append(page)

    def _page(self, page: Page, number: int) -> tuple[list[Word], list["_Grid"]]:
        area = float(page.width * page.height) or 1
        # A scanner may cut one page into several strips.
        pictures = sum(_cover(page, image) for image in page.images) / area
        words = _words(page)
        text = "".join(word.text for word in words)
        broken = sum(len(item) for item in BROKEN.findall(text))
        letters = sum(character.isalnum() for character in text) - broken
        if broken > len(text) * 0.1 or (
            letters < MIN_LETTERS and pictures > SCAN_COVER
        ):
            return self._scan(page, number, words if not broken else []), []
        if pictures > PICTURE_COVER:
            self._warn("IMAGES_SKIPPED", number)
        return words, _grids(page, words)

    def _scan(self, page: Page, number: int, words: list[Word]) -> list[Word]:
        try:
            scale = scale_for(float(page.width), float(page.height))
            found = read_scan(self._picture(number - 1, scale), scale)
        except ScanUnreadable:
            self._warn("UNREADABLE_PAGES", number)
            return words
        self._warn("SCANNED_PAGES", number)
        self.scanned.add(number)
        return found

    def _picture(self, index: int, scale: float) -> bytes:
        document = pypdfium2.PdfDocument(self.content)
        try:
            page = document[index]
            image = page.render(scale=scale, grayscale=True).to_pil()
            output = io.BytesIO()
            image.save(output, "PNG", compress_level=1)
            return output.getvalue()
        finally:
            document.close()

    def _arrange(
        self, lines: list[Line], grids: list["_Grid"], style: Style, number: int
    ) -> list[Block | Table]:
        """Text above, between and below ruled tables, in reading order."""
        result: list[Block | Table] = []
        for grid in sorted(grids, key=lambda item: item.box[1]):
            above = [line for line in lines if line.top < grid.box[1]]
            lines = [line for line in lines if line.top >= grid.box[1]]
            result.extend(read_lines(above, style, number))
            result.extend(grid.read(number))
        result.extend(read_lines(lines, style, number))
        if number in self.scanned:
            promote_titles(result)
        if any(isinstance(item, Table) and item.guessed for item in result):
            self._warn("TABLES_WITHOUT_LINES", number)
        return result


def _cover(page: Page, image: dict[str, Any]) -> float:
    x0, top, x1, bottom = page.bbox
    width = min(image["x1"], x1) - max(image["x0"], x0)
    height = min(image["bottom"], bottom) - max(image["top"], top)
    return max(width, 0) * max(height, 0)


def _words(page: Page) -> list[Word]:
    x0, top, x1, bottom = page.bbox
    upright = page.filter(
        lambda item: item["object_type"] != "char" or item.get("upright", True)
    ).dedupe_chars()
    words = [
        Word(
            word["text"],
            word["x0"],
            word["x1"],
            word["top"],
            word["bottom"],
            word["size"],
            bool(BOLD.search(word["fontname"])),
        )
        for word in upright.extract_words(
            x_tolerance_ratio=0.15, extra_attrs=["fontname", "size"]
        )
        if x0 <= (word["x0"] + word["x1"]) / 2 <= x1
        and top <= (word["top"] + word["bottom"]) / 2 <= bottom
    ]
    if sum(len(word.text) == 1 for word in words) > len(words) * 0.3:
        _mark_spaces(words, upright.chars)
    return words


def _mark_spaces(words: list[Word], characters: list[dict[str, Any]]) -> None:
    """In spread-out text only a written space tells where a word ends."""
    for item in characters:
        if not item["text"].isspace():
            continue
        middle = (item["top"] + item["bottom"]) / 2
        following = [
            word
            for word in words
            if word.top <= middle <= word.bottom and word.x0 >= item["x0"]
        ]
        if following:
            min(following, key=lambda word: word.x0).spaced = True


class _Grid:
    """A table drawn with lines. Its words are taken out of the page's text."""

    def __init__(self, box: Box, cells: list[Box], words: list[Word]):
        self.box = box
        self.cells = cells
        self.xs = sorted({round(cell[0]) for cell in cells})
        self.ys = sorted({round(cell[1]) for cell in cells})
        self.texts = {
            cell: clean(
                " ".join(line.text for line in group_lines(_inside(words, cell)))
            )
            for cell in cells
        }

    @property
    def is_table(self) -> bool:
        """Boxes drawn around ordinary text have few cells with words in them."""
        filled = [cell for cell, text in self.texts.items() if text]
        return (
            len({round(cell[0]) for cell in filled}) > 1
            and len({round(cell[1]) for cell in filled}) > 1
            and len(filled) >= max(4, len(self.cells) * 0.3)
        )

    def _at(self, x: float, y: float) -> Box | None:
        for cell in self.cells:
            if cell[0] - 1 <= x < cell[2] - 1 and cell[1] - 1 <= y < cell[3] - 1:
                return cell
        return None

    def read(self, page: int) -> list[Block | Table]:
        """A merged cell belongs to every row and column it covers."""
        grid = [[self._at(x + 1, y + 1) for x in self.xs] for y in self.ys]
        before: list[Block | Table] = []
        while len(grid) > 2 and grid[0][0] and set(grid[0]) == {grid[0][0]}:
            # One cell across the whole table is its title.
            before.append(Block("text", self.texts[grid[0][0]], page=page))
            grid = grid[1:]
        rows = [[self.texts[cell] if cell else "" for cell in row] for row in grid]
        top = grid[0]
        if len(rows) > 2 and any(
            cell and cell == after for cell, after in itertools.pairwise(top)
        ):
            # A heading over several columns joins the names below it.
            rows[1] = [
                lower if upper in ("", lower) else f"{upper}: {lower}".strip(": ")
                for upper, lower in zip(rows[0], rows[1], strict=True)
            ]
            rows = rows[1:]
        return [
            *(block for block in before if isinstance(block, Block) and block.text),
            Table(rows, list(self.xs), self.box[1], self.box[3], page, page),
        ]


def _inside(words: list[Word], box: Box) -> list[Word]:
    return [
        word
        for word in words
        if box[0] <= (word.x0 + word.x1) / 2 <= box[2]
        and box[1] <= (word.top + word.bottom) / 2 <= box[3]
    ]


def _grids(page: Page, words: list[Word]) -> list[_Grid]:
    """Ruled tables; their words are removed from the list."""
    result = []
    for found in page.find_tables():
        grid = _Grid(found.bbox, [cell for cell in found.cells if cell], words)
        if grid.is_table:
            result.append(grid)
            taken = {id(word) for word in _inside(words, found.bbox)}
            words[:] = [word for word in words if id(word) not in taken]
    return result


def _without_margins(
    pages: list[list[Line]], sizes: list[tuple[float, float]], scanned: set[int]
) -> list[list[Line]]:
    """Drop page numbers, and headers and footers that repeat on several pages."""

    for number in scanned:
        # The picture of a page may not fill it, so measure from the first line.
        if lines := pages[number - 1]:
            start = min(line.top for line in lines)
            sizes[number - 1] = (start, max(line.bottom for line in lines) - start)

    def in_margin(line: Line, size: tuple[float, float]) -> bool:
        start, height = size
        return line.bottom < start + height * MARGIN or line.top > start + height * (
            1 - MARGIN
        )

    def pattern(line: Line) -> str:
        return re.sub(r"\d+", "#", line.text.casefold())

    def long_words(line: Line) -> set[str]:
        return set(re.findall(r"[a-z]{4,}", line.text.casefold()))

    repeated = Counter(
        text
        for lines, size in zip(pages, sizes, strict=True)
        for text in {pattern(line) for line in lines if in_margin(line, size)}
    )
    enough = max(2, len(pages) * 0.4)
    # A letterhead is read a little differently on every scan, so compare its words.
    familiar = Counter(
        word
        for number in scanned
        for word in {
            word
            for line in pages[number - 1]
            if in_margin(line, sizes[number - 1])
            for word in long_words(line)
        }
    )
    usual = max(3, len(scanned) * 0.4)

    def keep(line: Line, number: int) -> bool:
        if not in_margin(line, sizes[number - 1]):
            return True
        if number in scanned:
            words = long_words(line)
            known = sum(familiar[word] >= usual for word in words)
            if not words or known >= len(words) * 0.6:
                return False
        return repeated[pattern(line)] < enough and not PAGE_NUMBER.match(line.text)

    return [
        [line for line in lines if keep(line, number)]
        for number, lines in enumerate(pages, start=1)
    ]


def _join_tables(parts: list[Block | Table]) -> list[Block | Table]:
    """Join a table that continues at the top of the next page."""
    result: list[Block | Table] = []
    for part in parts:
        last = result[-1] if result else None
        if (
            isinstance(part, Table)
            and isinstance(last, Table)
            and part.page == last.last_page + 1
            and len(part.columns) == len(last.columns)
            and all(
                abs(one - two) < 12
                for one, two in zip(part.columns, last.columns, strict=True)
            )
        ):
            rows = part.rows
            if rows[0] == last.rows[0]:
                rows = rows[1:]
            elif not rows[0][0] and len(rows) > 1:
                # The row above was cut by the end of the page.
                last.rows[-1] = [
                    " ".join(filter(None, pair))
                    for pair in zip(last.rows[-1], rows[0], strict=True)
                ]
                rows = rows[1:]
            last.rows.extend(rows)
            last.last_page = part.last_page
            continue
        result.append(part)
    return result


def _blocks(parts: list[Block | Table]) -> list[Block]:
    blocks = []
    for part in parts:
        if isinstance(part, Block):
            blocks.append(part)
        elif text := table(part.rows):
            blocks.append(
                Block("table", text, page=part.page, last_page=part.last_page)
            )
    return blocks
