"""Read PDF files: text, tables with and without lines, and scanned pages."""

import contextlib
import io
import itertools
import re
from collections import Counter
from collections.abc import Sequence
from statistics import median
from typing import Any

import pdfplumber
import pypdfium2
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException
from pdfplumber.utils.text import dedupe_chars, extract_words

from app.modules.knowledge.readers.blocks import (
    Block,
    ReadError,
    ReadResult,
    clean,
    table,
)
from app.modules.knowledge.readers.columns import reading_order
from app.modules.knowledge.readers.page_layout import (
    CUT,
    CUT_SPACED,
    SYMBOL_BULLETS,
    Line,
    Style,
    Table,
    Word,
    group_lines,
    join_lines,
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
# Reading the text in pictures takes seconds a page, so a long file reads only these.
MAX_PICTURE_PAGES = 60
MIN_PICTURE_WORDS = 5
# A page with more small shapes than this is a drawing or a pattern.
MAX_SHAPES = 2000
# Smaller text belongs to a picture of a page, or is not meant to be read.
MIN_SIZE = 4.0
# Font names say how heavy their letters are. Headings are heavier than the text.
WEIGHTS = (
    (4, re.compile(r"demi|semi", re.IGNORECASE)),
    (5, re.compile(r"bold|black|heavy|ultra", re.IGNORECASE)),
    (3, re.compile(r"medium|-md", re.IGNORECASE)),
    (1, re.compile(r"light|thin|-lt|book", re.IGNORECASE)),
)
# Letters in these fonts are drawn as ticks, boxes and arrows.
SIGNS = re.compile(r"wingdings|webdings|dingbats", re.IGNORECASE)
PAGE_NUMBER = re.compile(
    r"^\W*(?:page\s*)?(?:\d{1,4}|[ivxl]{1,6})(?:\s*(?:of|/)\s*\d{1,4})?\W*$",
    re.IGNORECASE,
)
# Characters a PDF cannot name: missing, private or replaced.
BROKEN = re.compile(rf"\(cid:\d+\)|(?![{SYMBOL_BULLETS}])[\ue000-\uf8ff\ufffd]")
CUT_WORD = re.compile(rf"(\w+)([{CUT}{CUT_SPACED}])(\w+)")
WORD = re.compile(r"\w+(?:-\w+)*")

Box = tuple[float, float, float, float]


def read_pdf(content: bytes) -> ReadResult:
    try:
        content = _with_form_values(content)
        with pdfplumber.open(io.BytesIO(content)) as document:
            if len(document.pages) > MAX_PAGES:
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


def _with_form_values(content: bytes) -> bytes:
    """The same file with the values typed into its form fields as ordinary text."""
    if b"/AcroForm" not in content and b"/ObjStm" not in content:
        return content
    try:
        with contextlib.closing(pypdfium2.PdfDocument(content)) as document:
            if (
                len(document) > MAX_PAGES
                or document.get_formtype() == pypdfium2.raw.FORMTYPE_NONE
            ):
                return content
            # Draws the fields that hold a value but no picture of it.
            document.init_forms()
            for index in range(len(document)):
                with contextlib.closing(document[index]) as page:
                    pypdfium2.raw.FPDFPage_Flatten(
                        page, pypdfium2.raw.FLAT_NORMALDISPLAY
                    )
            output = io.BytesIO()
            document.save(output)
            return output.getvalue()
    except pypdfium2.PdfiumError:
        # The reader says what is wrong with the file, or reads it without the values.
        return content


def _turned(page: Page) -> int:
    """How far to turn a page whose text mostly runs up or down. 0 when it is level."""
    directions = Counter(
        0 if item.get("upright", True) else 90 if item["matrix"][1] > 0 else 270
        for item in page.chars
        if not item["text"].isspace()
    )
    return directions.most_common(1)[0][0] if directions else 0


class _Reader:
    def __init__(self, content: bytes):
        self.content = content
        self.warnings: dict[str, list[int]] = {}
        self.scanned: set[int] = set()
        # Words found inside pictures, by page.
        self.in_pictures: dict[int, list[Word]] = {}
        # The file and position of the page being read, to draw it when needed.
        self.source = content, 0

    def read(self, pages: Sequence[Page]) -> ReadResult:
        words: list[list[Word]] = []
        grids: list[list[_Grid]] = []
        sizes = []
        for number, page in enumerate(pages, start=1):
            self.source = self.content, number - 1
            if turn := _turned(page):
                single = self._turn(number - 1, turn)
                self.source = single, 0
                with pdfplumber.open(io.BytesIO(single)) as document:
                    level = document.pages[0]
                    found, tables = self._page(level, number)
                    size = float(level.bbox[1]), float(level.height)
            else:
                found, tables = self._page(page, number)
                size = float(page.bbox[1]), float(page.height)
            words.append(found)
            grids.append(tables)
            sizes.append(size)
            page.close()
        _mark_bold(words)
        lines = _without_margins(
            [group_lines(items) for items in words], sizes, self.scanned
        )
        areas = [
            self._areas(
                [word for line in page_lines for word in line.words], tables, number
            )
            for number, (page_lines, tables) in enumerate(
                zip(lines, grids, strict=True), start=1
            )
        ]
        style = Style.of([line for page in areas for area, _ in page for line in area])
        _drop_repeated(self.in_pictures)
        parts: list[Block | Table] = []
        for number, page_areas in enumerate(areas, start=1):
            for area, tables in page_areas:
                parts.extend(self._arrange(area, tables, style, number))
            parts.extend(self._picture_blocks(number))
        parts = _whole_words(_join_paragraphs(parts))
        if not self.warnings.get("IMAGES_SKIPPED", [0]):
            del self.warnings["IMAGES_SKIPPED"]
        blocks = _blocks(_join_tables(parts))
        if not blocks and "UNREADABLE_PAGES" in self.warnings:
            raise ReadError("UNREADABLE_SCAN")
        return ReadResult(blocks, self.warnings, len(pages))

    def _turn(self, index: int, turn: int) -> bytes:
        """The same page on its own, with its text level."""
        source = pypdfium2.PdfDocument(self.content)
        single = pypdfium2.PdfDocument.new()
        try:
            single.import_pages(source, [index])
            page = single[0]
            page.set_rotation((page.get_rotation() + turn) % 360)
            output = io.BytesIO()
            single.save(output)
            return output.getvalue()
        finally:
            single.close()
            source.close()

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
            self._read_pictures(page, number, words)
        return words, _grids(page, words)

    def _read_pictures(self, page: Page, number: int, words: list[Word]) -> None:
        """Words drawn inside a picture, such as a title on a poster."""
        if len(self.in_pictures) >= MAX_PICTURE_PAGES:
            return
        self.in_pictures[number] = []
        scale = scale_for(float(page.width), float(page.height))
        try:
            found = read_scan(self._picture(scale), scale, sure=True)
        except ScanUnreadable:
            return
        x0, top, *_ = page.bbox
        for image in page.images:
            box = (
                image["x0"] - x0 + 1,
                image["top"] - top + 1,
                image["x1"] - x0 - 1,
                image["bottom"] - top - 1,
            )
            inside = [
                word
                for word in _inside(found, box)
                if not any(
                    word.x0 + x0 < other.x1
                    and word.x1 + x0 > other.x0
                    and word.top + top < other.bottom
                    and word.bottom + top > other.top
                    for other in words
                )
            ]
            if sum(len(word.text) > 2 for word in inside) >= MIN_PICTURE_WORDS:
                self.in_pictures[number].extend(inside)
                taken = {id(word) for word in inside}
                found = [word for word in found if id(word) not in taken]

    def _picture_blocks(self, number: int) -> list[Block]:
        """Kept apart from the page's own text, which is certain to be right."""
        blocks = [
            Block("text", block.text, page=number)
            for area in reading_order(self.in_pictures.get(number, []))
            for block in read_lines(group_lines(area), Style(10), number)
            if isinstance(block, Block)
        ]
        if blocks:
            self._warn("PICTURE_TEXT", number)
            self.warnings["IMAGES_SKIPPED"].remove(number)
        return blocks

    def _scan(self, page: Page, number: int, words: list[Word]) -> list[Word]:
        try:
            scale = scale_for(float(page.width), float(page.height))
            found = read_scan(self._picture(scale), scale)
        except ScanUnreadable:
            self._warn("UNREADABLE_PAGES", number)
            return words
        self._warn("SCANNED_PAGES", number)
        self.scanned.add(number)
        return found

    def _picture(self, scale: float) -> bytes:
        content, index = self.source
        document = pypdfium2.PdfDocument(content)
        try:
            image = document[index].render(scale=scale, grayscale=True).to_pil()
            output = io.BytesIO()
            image.save(output, "PNG", compress_level=1)
            return output.getvalue()
        finally:
            document.close()

    def _areas(
        self, words: list[Word], grids: list["_Grid"], number: int
    ) -> list[tuple[list[Line], list["_Grid"]]]:
        """Columns and other separate areas of a page, in reading order."""
        items: list[Word | _Grid] = [*words, *grids]
        areas = reading_order(items)
        if len(areas) > 1:
            self._warn("SEVERAL_COLUMNS", number)
        return [
            (
                group_lines([item for item in area if isinstance(item, Word)]),
                [item for item in area if isinstance(item, _Grid)],
            )
            for area in areas
        ]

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
    characters = [
        item
        for item in page.chars
        if item.get("upright", True) and item["size"] >= MIN_SIZE
    ]
    places = {(c["text"], round(c["x0"]), round(c["top"])) for c in characters}
    if len(places) < len(characters):
        # Some programs print a letter twice to make it look bold.
        characters = dedupe_chars(characters)
    words = [
        Word(
            "•" if SIGNS.search(word["fontname"]) else word["text"],
            word["x0"],
            word["x1"],
            word["top"],
            word["bottom"],
            word["size"],
            weight=_weight(word["fontname"]),
        )
        for word in extract_words(
            characters, x_tolerance_ratio=0.15, extra_attrs=["fontname", "size"]
        )
        if x0 <= (word["x0"] + word["x1"]) / 2 <= x1
        and top <= (word["top"] + word["bottom"]) / 2 <= bottom
    ]
    if sum(len(word.text) == 1 for word in words) > len(words) * 0.3:
        _mark_spaces(words, characters)
    return [*words, *_drawn_bullets(page, words)]


def _drawn_bullets(page: Page, words: list[Word]) -> list[Word]:
    """Design programs draw the dot or box before a list item as a small shape."""
    shapes = [
        item
        for item in [*page.curves, *page.rects, *page.images]
        if 1.2 <= item["width"] <= 12
        and 0.7 <= item["width"] / (item["height"] or 1) <= 1.4
    ]
    if not shapes or len(shapes) > MAX_SHAPES:
        return []
    columns: dict[tuple[int, int], list[tuple[dict[str, Any], Word, float]]] = {}
    for item in shapes:
        middle = (item["top"] + item["bottom"]) / 2
        beside = [
            word
            for word in words
            if word.top <= middle <= word.bottom
            and word.x1 > item["x0"] - word.size
            and word.x0 < item["x1"] + word.size * 3
        ]
        first = min(beside, key=lambda word: word.x0, default=None)
        if (
            first is None
            or first.x0 < item["x1"] - 1
            or not first.size * 0.12 <= item["width"] <= first.size
        ):
            continue
        height = (middle - first.top) / (first.bottom - first.top)
        key = round(item["x0"]), round(item["width"])
        columns.setdefault(key, []).append((item, first, height))
    bullets: dict[tuple[int, int], Word] = {}
    for found in columns.values():
        heights = [height for *_, height in found]
        # Bullets stand at one height beside every line; parts of a drawing do not.
        if max(heights) - min(heights) > 0.15 or not 0.25 < median(heights) < 0.8:
            continue
        for item, first, _ in found:
            bullets[round(first.x0), round(first.top)] = Word(
                "•",
                item["x0"],
                item["x1"],
                first.top,
                first.bottom,
                first.size,
                weight=first.weight,
            )
    return list(bullets.values())


def _weight(font: str) -> int:
    return next((weight for weight, name in WEIGHTS if name.search(font)), 2)


def _drop_repeated(pictures: dict[int, list[Word]]) -> None:
    """A logo or letterhead says the same on every page."""
    pages = Counter(
        text
        for words in pictures.values()
        for text in {word.text.casefold() for word in words}
    )
    for number, words in pictures.items():
        if words and all(pages[word.text.casefold()] >= 3 for word in words):
            pictures[number] = []


def _mark_bold(pages: list[list[Word]]) -> None:
    """Bold means heavier than most of the document, not a word in a font's name."""
    letters: Counter[int] = Counter()
    for words in pages:
        for word in words:
            letters[word.weight] += len(word.text)
    usual = letters.most_common(1)[0][0] if letters else 2
    for words in pages:
        for word in words:
            word.bold = word.weight > usual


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
        # A box drawn around two columns of text is not a cell.
        self.around_columns = any(
            len(inside) > 25 and len(reading_order(inside)) > 1
            for inside in (_inside(words, cell) for cell in cells)
        )
        self.xs = sorted({round(cell[0]) for cell in cells})
        self.ys = sorted({round(cell[1]) for cell in cells})
        self.texts = {
            cell: clean(
                " ".join(line.text for line in group_lines(_inside(words, cell)))
            )
            for cell in cells
        }

    @property
    def x0(self) -> float:
        return self.box[0]

    @property
    def x1(self) -> float:
        return self.box[2]

    @property
    def top(self) -> float:
        return self.box[1]

    @property
    def bottom(self) -> float:
        return self.box[3]

    @property
    def is_table(self) -> bool:
        """Boxes drawn around ordinary text have few cells with words in them."""
        filled = [cell for cell, text in self.texts.items() if text]
        if self.around_columns:
            return False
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
    # Facing pages and chapters have their own headers, so few pages may share one.
    enough = min(max(2, len(pages) * 0.4), max(3, len(pages) * 0.1))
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


def _join_paragraphs(parts: list[Block | Table]) -> list[Block | Table]:
    """Join a sentence that goes on in the next column or on the next page."""
    result: list[Block | Table] = []
    for part in parts:
        last = result[-1] if result else None
        if (
            isinstance(part, Block)
            and isinstance(last, Block)
            and part.kind == last.kind == "text"
            and part.text[:1].islower()
            and not last.text.endswith((".", ":", ";", "?", "!"))
            and len(last.text) > 40
        ):
            last.text = join_lines(last.text, part.text)
            if part.page != last.page:
                last.last_page = part.page
            continue
        result.append(part)
    return result


def _whole_words(parts: list[Block | Table]) -> list[Block | Table]:
    """Decide for each word cut at a line end whether its hyphen belongs to it."""
    blocks = [part for part in parts if isinstance(part, Block)]
    known = {
        word.casefold()
        for block in blocks
        for word in WORD.findall(CUT_WORD.sub(" ", block.text))
    }

    def whole(match: re.Match[str]) -> str:
        first, mark, second = match.groups()
        joined = first + second
        hyphened = f"{first}-{second}" if mark == CUT else f"{first} - {second}"
        if hyphened.casefold() in known:
            return hyphened
        if joined.casefold() in known or first.casefold() not in known:
            return joined
        return hyphened

    for block in blocks:
        block.text = (
            CUT_WORD.sub(whole, block.text).replace(CUT, "-").replace(CUT_SPACED, " - ")
        )
    return parts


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
