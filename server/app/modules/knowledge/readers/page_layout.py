"""Turn words with positions into headings, paragraphs and tables.

Used for text in a PDF and for words read from a scan, so both follow the same rules.
"""

import itertools
import re
from collections import Counter
from dataclasses import dataclass, field
from statistics import median

from app.modules.knowledge.readers.blocks import Block, clean, heading_level

BOLD_LEVEL = 6
MAX_HEADING = 110
# This much larger than the running text, every line is part of a title.
BIG = 1.4
# Marks where a word was cut at the end of a line, until the whole text is known.
CUT = "\x1f"
CUT_SPACED = "\x1e"
MIN_TABLE_LINES = 3
# Two columns of running text, not a table: this many words on a typical line.
PROSE_WORDS = 4
# The \uf0.. characters are bullets in the Symbol and Wingdings fonts.
SYMBOL_BULLETS = "\uf0b7\uf0a7\uf0d8\uf0fc\uf076\uf0e0\uf0a8\uf06e\uf071\uf02d"
BULLET = re.compile(
    rf"^(?:[•●▪■□◆◇❖◦‣⁃∙·○►▶➔❑❒➢➤✓✔☐☑*\u2013\u2014{SYMBOL_BULLETS}-]|o(?=\s))\s*(?=\S)"
)
LETTERED = re.compile(r"^\(?(?:[a-z]|[ivx]{1,4}|\d{1,2})[.)]\s", re.IGNORECASE)
MARKER = re.compile(
    rf"^(?:[•●▪■□◆◇❖◦‣○►▶➔❑❒➢➤✓✔☐☑{SYMBOL_BULLETS}]|\(?(?:[a-z]|[ivx]{{1,4}}|\d{{1,2}})[.)])$",
    re.IGNORECASE,
)
# An address or telephone number may stand out, but it is not a heading.
CONTACT = re.compile(r"https?://|www\.|\S@\S|\d{3}[- ]?\d{3,}", re.IGNORECASE)
LEADER = re.compile(r"(?:\.\s?){5,}\s*\d*\s*$")


@dataclass
class Word:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    size: float
    bold: bool = False
    # How heavy the font is, from 1 (light) to 5 (bold).
    weight: int = 2
    # The file has a space before this word, known only for spread-out letters.
    spaced: bool = False


@dataclass
class Line:
    words: list[Word]

    @property
    def text(self) -> str:
        return clean(" ".join(word.text for word in self.words))

    @property
    def x0(self) -> float:
        return self.words[0].x0

    @property
    def x1(self) -> float:
        return max(word.x1 for word in self.words)

    @property
    def top(self) -> float:
        return min(word.top for word in self.words)

    @property
    def bottom(self) -> float:
        return max(word.bottom for word in self.words)

    @property
    def size(self) -> float:
        return Counter(round(word.size * 2) / 2 for word in self.words).most_common(1)[
            0
        ][0]

    @property
    def bold(self) -> bool:
        return all(word.bold for word in self.words)


@dataclass
class Table:
    """Rows found on one page, before tables that continue are joined."""

    rows: list[list[str]]
    columns: list[float]
    top: float
    bottom: float
    page: int
    last_page: int
    guessed: bool = False


@dataclass
class Style:
    """Text sizes of the whole document, which show what a heading looks like."""

    body: float
    headings: list[float] = field(default_factory=list)

    @classmethod
    def of(cls, lines: list[Line]) -> "Style":
        used: Counter[float] = Counter()
        for line in lines:
            used[line.size] += len(line.text)
        if not used:
            return cls(10)
        body = used.most_common(1)[0][0]
        # Several lines in a row are running text in a larger size, not a heading.
        running = {
            size
            for size, group in itertools.groupby(lines, key=lambda line: line.size)
            if size < body * BIG and sum(1 for _ in group) >= 4
        }
        larger = sorted(
            (size for size in used if size >= body * 1.12 and size not in running),
            reverse=True,
        )
        return cls(body, larger)


def group_lines(words: list[Word]) -> list[Line]:
    lines: list[list[Word]] = []
    for word in sorted(words, key=lambda item: (item.top, item.x0)):
        middle = (word.top + word.bottom) / 2
        for line in reversed(lines[-4:]):
            if line[0].top <= middle <= line[0].bottom:
                line.append(word)
                break
        else:
            lines.append([word])
    return [Line(_close_up(sorted(line, key=lambda item: item.x0))) for line in lines]


def _close_up(words: list[Word]) -> list[Word]:
    """Join letters that a design spread apart: "V i s i o n" is one word."""
    single = sum(len(word.text) == 1 for word in words)
    if len(words) < 5 or single < len(words) * 0.6:
        return words
    gaps = [after.x0 - before.x1 for before, after in itertools.pairwise(words)]
    marked = any(word.spaced for word in words)
    limit = median(gaps) + words[0].size * 0.12
    result = [words[0]]
    letters = [len(words[0].text) == 1]
    for gap, word in zip(gaps, words[1:], strict=True):
        last = result[-1]
        near = (
            gap <= words[0].size * 1.5 and not word.spaced if marked else gap <= limit
        )
        letter = len(word.text) == 1
        # A whole word beside spread-out letters stays a word.
        if near and letter and letters[-1]:
            result[-1] = Word(
                last.text + word.text,
                last.x0,
                word.x1,
                min(last.top, word.top),
                max(last.bottom, word.bottom),
                last.size,
                last.bold and word.bold,
                min(last.weight, word.weight),
                last.spaced,
            )
        else:
            result.append(word)
            letters.append(letter)
    return result


@dataclass
class Piece:
    """A stretch of a line without a wide gap."""

    x0: float
    x1: float
    top: float
    bottom: float


def pieces_of(line: Line, gap: float) -> list[Piece]:
    """Stretches of a line without a gap wider than this.

    A bullet or number belongs to its text, however far it hangs to the left.
    """
    pieces: list[Piece] = []
    room = gap
    for word in line.words:
        joins = pieces and word.x0 - pieces[-1].x1 <= room
        # Only the first word of a stretch can be a bullet or number.
        room = word.size * 6 if not joins and MARKER.match(word.text) else gap
        if joins:
            last = pieces[-1]
            last.x1 = max(last.x1, word.x1)
            last.top = min(last.top, word.top)
            last.bottom = max(last.bottom, word.bottom)
        else:
            pieces.append(Piece(word.x0, word.x1, word.top, word.bottom))
    return pieces


def columns_of(lines: list[Line]) -> list[tuple[float, float]]:
    """Areas separated by a gap that no line crosses."""
    size = median(line.size for line in lines)
    merged: list[tuple[float, float]] = []
    for x0, x1 in sorted(
        (piece.x0, piece.x1) for line in lines for piece in pieces_of(line, size * 0.6)
    ):
        if merged and x0 - merged[-1][1] <= size * 0.6:
            merged[-1] = (merged[-1][0], max(merged[-1][1], x1))
        else:
            merged.append((x0, x1))
    return merged


def _runs(lines: list[Line]) -> list[tuple[int, int]]:
    """Stretches of neighbouring lines that keep a common gap between columns."""
    runs: list[tuple[int, int]] = []
    start = 0
    while start < len(lines):
        if len(pieces_of(lines[start], lines[start].size * 1.2)) < 2:
            start += 1
            continue
        end = start + 1
        while end < len(lines):
            line, previous = lines[end], lines[end - 1]
            if line.top - previous.bottom > line.size * 2.5:
                break
            if len(columns_of(lines[start : end + 1])) < 2:
                break
            single = len(pieces_of(line, line.size * 1.2)) < 2
            # A full stop in a single column means ordinary text started again.
            if single and _spans(line, columns_of(lines[start:end])):
                break
            end += 1
        while end > start and len(pieces_of(lines[end - 1], lines[end - 1].size)) < 2:
            # Trailing lines with one piece are text below the table, unless they
            # continue a cell that is not in the first column.
            if lines[end - 1].x0 > columns_of(lines[start:end])[0][1]:
                break
            end -= 1
        split = [
            line
            for line in lines[start:end]
            if len(pieces_of(line, line.size * 1.2)) >= 2
        ]
        if len(split) >= MIN_TABLE_LINES:
            runs.append((start, end))
            start = end
        else:
            start += 1
    return runs


def _spans(line: Line, columns: list[tuple[float, float]]) -> bool:
    """Whether the line is wider than the column it starts in."""
    for x0, x1 in columns:
        if x0 - 3 <= line.x0 <= x1:
            return line.x1 > x1 + line.size * 2
    return True


def is_prose(lines: list[Line], columns: list[tuple[float, float]]) -> bool:
    """Whether most words stand in two or more columns of running text."""
    rows = _guess_rows(lines, columns)
    named = sum(bool(row[0]) for row in rows)
    if (
        _row_gaps(lines)[1]
        and len(rows) >= MIN_TABLE_LINES
        and len(lines) / len(rows) <= 4
        and named >= len(rows) * 0.6
    ):
        # The same gaps cross every column, so these are the rows of a table.
        return False
    total = prose = running = 0
    for x0, x1 in columns:
        counts = [
            count
            for line in lines
            if (count := sum(x0 - 1 <= word.x0 <= x1 for word in line.words))
        ]
        total += sum(counts)
        if median(counts) >= PROSE_WORDS and len(counts) >= len(lines) * 0.4:
            prose += sum(counts)
            running += 1
    return running > 1 and prose >= total * 0.7


def _row_gaps(lines: list[Line]) -> tuple[list[float], float]:
    """Space between lines, and the space that starts a new row (0 when unclear)."""
    gaps = [after.top - before.bottom for before, after in itertools.pairwise(lines)]
    size = median(line.size for line in lines)
    spaced = gaps and max(gaps) - min(gaps) > size * 0.35
    return gaps, max((max(gaps) + min(gaps)) / 2, 0.1) if spaced else 0.0


def _guess_rows(
    lines: list[Line], columns: list[tuple[float, float]]
) -> list[list[str]]:
    # Rows with space between them are told apart by it; tight rows by column one.
    gaps, limit = _row_gaps(lines)
    rows: list[list[str]] = []
    for position, line in enumerate(lines):
        cells = [
            " ".join(word.text for word in line.words if x0 - 1 <= word.x0 <= x1)
            for x0, x1 in columns
        ]
        new = position == 0 or (gaps[position - 1] > limit if limit else bool(cells[0]))
        if new:
            rows.append(cells)
        else:
            rows[-1] = [
                " ".join(filter(None, pair))
                for pair in zip(rows[-1], cells, strict=True)
            ]
    return rows


def read_lines(lines: list[Line], style: Style, page: int) -> list[Block | Table]:
    """Blocks in reading order. Columns of running text are read one by one."""
    result: list[Block | Table] = []
    position = 0
    for start, end in _runs(lines):
        result.extend(_text_blocks(lines[position:start], style, page))
        position = end
        run = lines[start:end]
        columns = columns_of(run)
        if is_prose(run, columns):
            for x0, x1 in columns:
                part = [
                    Line(words)
                    for line in run
                    if (words := [w for w in line.words if x0 - 1 <= w.x0 <= x1])
                ]
                result.extend(_text_blocks(part, style, page))
        else:
            result.append(
                Table(
                    _guess_rows(run, columns),
                    [x0 for x0, _ in columns],
                    run[0].top,
                    run[-1].bottom,
                    page,
                    page,
                    guessed=True,
                )
            )
    result.extend(_text_blocks(lines[position:], style, page))
    return result


def _heading(line: Line, text: str, style: Style) -> int | None:
    letters = [character for character in text if character.isalpha()]
    big = line.size >= style.body * BIG
    if (
        not letters
        or len(text) > MAX_HEADING * (2 if big else 1)
        or text.endswith((".", ",", ";"))
        or BULLET.match(text)
        or CONTACT.search(text)
    ):
        return None
    if line.size in style.headings:
        return min(1 + style.headings.index(line.size), 4)
    if level := heading_level(text):
        numbered = min(len(style.headings), 2) + level
        if line.bold or "." in text.split()[0].rstrip("."):
            return min(numbered, BOLD_LEVEL)
    capitals = len(letters) > 3 and "".join(letters).isupper()
    if (line.bold or capitals) and not text.endswith((":", "?", "!")):
        return BOLD_LEVEL
    return None


def _wraps(line: Line, after: Line, width: float) -> bool:
    """Whether the line ended because the next word did not fit."""
    first = after.words[0]
    needed = line.x1 - line.x0 + line.size * 0.2 + first.x1 - first.x0
    return needed > width


def _title_lines(lines: list[Line], start: int, style: Style, width: float) -> int:
    """How many lines from here share one style and read as one title."""
    first = lines[start]
    limit = first.size * (1.0 if first.size >= style.body * BIG else 0.8)
    end = start + 1
    while end < len(lines):
        line, previous = lines[end], lines[end - 1]
        if (
            line.size != first.size
            or line.bold != first.bold
            or line.top - previous.bottom > limit
            or BULLET.match(line.text)
            or heading_level(line.text)
            or LETTERED.match(line.text)
            or not (first.size >= style.body * BIG or _wraps(previous, line, width))
        ):
            break
        end += 1
    return end - start


def join_lines(text: str, after: str) -> str:
    if text.endswith("-") and after[:1].islower():
        # Some files write "strate -" at the end of a line.
        if text[-2:-1].isalpha():
            return text[:-1] + CUT + after
        if text[-2:-1] == " " and text[-3:-2].isalpha():
            return text[:-2] + CUT_SPACED + after
    return f"{text} {after}"


def _text_blocks(lines: list[Line], style: Style, page: int) -> list[Block]:
    lines = [line for line in lines if line.text]
    blocks: list[Block] = []
    gaps = [
        gap
        for before, after in itertools.pairwise(lines)
        if 0 <= (gap := after.top - before.bottom) < before.size * 2
    ]
    usual = median(gaps) if gaps else 0.0
    left = min((line.x0 for line in lines), default=0.0)
    right = max((line.x1 for line in lines), default=0.0)
    previous: Line | None = None
    # Where the current list item starts.
    item: float | None = None
    position = 0
    while position < len(lines):
        line = lines[position]
        text = line.text
        if LEADER.search(text):
            # A table of contents only repeats the headings.
            previous = None
            position += 1
            continue
        count = _title_lines(lines, position, style, right - left)
        title = text
        for other in lines[position + 1 : position + count]:
            title = join_lines(title, other.text)
        gap = line.top - previous.bottom if previous else 0.0
        close = previous is not None and gap <= usual + line.size * 0.35
        level = _heading(line, title, style)
        if (
            level == BOLD_LEVEL
            and close
            and previous
            and previous.size == line.size
            and previous.x1 > right - (right - left) * 0.15
            and not previous.text.endswith((".", ":", "?", "!"))
        ):
            # Bold words in the middle of a sentence.
            level, count = None, 1
        if level:
            blocks.append(Block("heading", title, level, page))
            position += count
            previous = lines[position - 1]
            continue
        position += 1
        last = blocks[-1] if blocks else None
        bullet = BULLET.match(text)
        starts = bool(bullet or LETTERED.match(text))
        if bullet:
            text = f"- {text[bullet.end() :]}"
        # A short line that ends a sentence also ends its paragraph.
        ended = (
            previous is not None
            and previous.x1 < right - (right - previous.x0) * 0.2
            and previous.text.endswith((".", ":", "?", "!"))
        )
        # So does a clear change of size, and text left of the list item above it.
        ended = ended or (
            previous is not None
            and (
                abs(previous.size - line.size) > line.size * 0.15
                or (item is not None and line.x0 < item - line.size * 0.3)
            )
        )
        if starts:
            item = line.x0
        elif ended or not close:
            item = None
        label = (
            last is not None
            and last.kind == "text"
            and last.text[-1:].isdigit()
            and not any(character.isalpha() for character in last.text)
            and gap <= line.size * 1.5
        )
        if label and last and not starts:
            # A large number and what it counts.
            last.text = f"{last.text} {text}"
        elif last and last.kind == "text" and close and not starts and not ended:
            last.text = join_lines(last.text, text)
        else:
            blocks.append(Block("text", text, page=page))
        previous = line
    return _without_lists(blocks)


def _without_lists(blocks: list[Block]) -> list[Block]:
    """Three headings of one kind with nothing between them are a list."""
    result: list[Block] = []
    for (kind, level), group in itertools.groupby(
        blocks, key=lambda block: (block.kind, block.level)
    ):
        items = list(group)
        if kind == "heading" and len(items) >= 3:
            items = [Block("text", item.text, page=item.page) for item in items]
        result.extend(items)
    return result


def promote_titles(blocks: list[Block | Table]) -> None:
    """Find headings on a scan, where bold and larger text cannot be recognised.

    A short line standing alone above a longer paragraph is its title.
    """
    for block, after in itertools.pairwise(blocks):
        if (
            isinstance(block, Block)
            and isinstance(after, Block)
            and block.kind == after.kind == "text"
            and len(block.text) <= 90
            and len(block.text) * 2 < len(after.text)
            and block.text[0].isupper()
            and not block.text.endswith((".", ",", ";", "-"))
            and not after.text.startswith("- ")
            and not after.text[0].islower()
        ):
            block.kind, block.level = "heading", BOLD_LEVEL
            block.text = block.text.rstrip(":")
