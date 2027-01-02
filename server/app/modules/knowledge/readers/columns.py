"""Put the words of a page in reading order before they become lines.

A page is cut at its empty strips, again and again, until every area holds one column.
Cutting comes first because two columns rarely share their line positions: lines built
across a strip would mix unrelated sentences. A table also has empty strips, so a strip
is only used when the text beside it does not form rows.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Protocol

from app.modules.knowledge.readers.page_layout import (
    BULLET,
    LETTERED,
    Line,
    Word,
    columns_of,
    group_lines,
    is_prose,
    pieces_of,
)

MAX_DEPTH = 24
# Lines on both sides, and the width of the strip compared with the text size. A few
# lines need a wide strip, because ordinary text can have a gap in the same place.
ENOUGH = ((2, 2.0), (3, 1.2), (6, 0.7))


class Box(Protocol):
    """A word, or a table that must stay whole."""

    @property
    def x0(self) -> float: ...
    @property
    def x1(self) -> float: ...
    @property
    def top(self) -> float: ...
    @property
    def bottom(self) -> float: ...


@dataclass(frozen=True)
class _Strip:
    left: float
    right: float
    top: float
    bottom: float
    lines: int


def reading_order[T: Box](items: Sequence[T]) -> list[list[T]]:
    """Areas in the order a person reads them, each with one column of text."""
    return [area for area in _cut(list(items), 0) if area]


def _middle(item: Box) -> float:
    return (item.top + item.bottom) / 2


def _words(items: Sequence[Box]) -> list[Word]:
    return [item for item in items if isinstance(item, Word)]


def _cut[T: Box](items: list[T], depth: int) -> list[list[T]]:
    words = _words(items)
    if depth > MAX_DEPTH or len(words) < 4:
        return [items]
    size = median(word.size for word in words)
    rows: list[_Strip] = []
    for strip in _strips(items, size):
        if any(
            table.top - 1 <= strip.top and strip.bottom <= table.bottom + 1
            for table in rows
        ):
            # Part of something already known to have rows.
            continue
        inside = [item for item in items if strip.top <= _middle(item) <= strip.bottom]
        left = [item for item in inside if item.x1 <= strip.left + 0.5]
        right = [item for item in inside if item.x1 > strip.left + 0.5]
        if not _are_columns(_words(left), _words(right), size):
            rows.append(strip)
            continue
        if (row := _next_row(left, right, size)) is not None:
            above = [item for item in items if _middle(item) < row]
            below = [item for item in items if _middle(item) >= row]
            return _cut(above, depth + 1) + _cut(below, depth + 1)
        above = [item for item in items if _middle(item) < strip.top]
        below = [item for item in items if _middle(item) > strip.bottom]
        return [
            area
            for part in (above, left, right, below)
            if part
            for area in _cut(part, depth + 1)
        ]
    return [items]


def _strips(items: Sequence[Box], size: float) -> list[_Strip]:
    """Empty upright strips with text on both sides, the longest first."""
    found: dict[tuple[int, int, int], _Strip] = {}
    lines = group_lines(_words(items))
    tables = [item for item in items if not isinstance(item, Word)]
    for enough, wide in ENOUGH:
        # Words closer than the strip is wide belong together and block it.
        pieces: list[Box] = [*tables]
        for line in lines:
            pieces.extend(pieces_of(line, size * wide))
        for edge in sorted({round(piece.x1, 1) for piece in pieces}):
            for strip in _free(pieces, edge + 0.1, size, size * wide):
                if strip.lines >= enough:
                    key = (round(strip.left), round(strip.top), round(strip.bottom))
                    found.setdefault(key, strip)
    return sorted(
        found.values(),
        key=lambda item: (-(item.bottom - item.top), item.left - item.right),
    )


def _free(
    pieces: Sequence[Box], edge: float, size: float, width: float
) -> Iterator[_Strip]:
    """Free stretches between the pieces that stand in the strip from this edge."""
    blocked = sorted(
        (item.top, item.bottom)
        for item in pieces
        if item.x0 < edge + width - 0.5 and item.x1 > edge
    )
    free, start = [], float("-inf")
    for top, bottom in blocked:
        if top > start:
            free.append((start, top))
        start = max(start, bottom)
    free.append((start, float("inf")))
    for top, bottom in free:
        inside = [item for item in pieces if top <= _middle(item) <= bottom]
        left = [item for item in inside if item.x1 <= edge]
        right = [item for item in inside if item.x1 > edge]
        if not left or not right:
            continue
        # Count only the lines that stand beside each other.
        first = max(min(i.top for i in left), min(i.top for i in right))
        last = min(max(i.bottom for i in left), max(i.bottom for i in right))
        lines = min(
            _line_count([i for i in side if first <= _middle(i) <= last], size)
            for side in (left, right)
        )
        yield _Strip(
            max(item.x1 for item in left),
            min(item.x0 for item in right),
            min(item.top for item in inside),
            max(item.bottom for item in inside),
            lines,
        )


def _line_count(items: Sequence[Box], size: float) -> int:
    count, last = 0, float("-inf")
    for middle in sorted(_middle(item) for item in items):
        if middle - last > size * 0.5:
            count += 1
            last = middle
    return count


def _are_columns(left: list[Word], right: list[Word], size: float) -> bool:
    if not left or not right:
        # A table with text beside it.
        return True
    sides = [group_lines(left), group_lines(right)]
    if any(
        median(len(line.text) for line in lines) <= 4 or _only_markers(lines)
        for lines in sides
    ):
        # Numbers or bullets hanging beside their text, or page numbers after a title.
        return False
    if all(_has_bullets(lines) for lines in sides):
        return True
    if all(len(ls) > 1 and ls[0].size >= ls[1].size * 1.4 for ls in sides):
        # Blocks that each start with a large number or title.
        return True
    fewer, more = sorted(sides, key=len)
    middles = [(line.top + line.bottom) / 2 for line in more]
    level = sum(
        any(
            abs((line.top + line.bottom) / 2 - middle) <= size * 0.25
            for middle in middles
        )
        for line in fewer
    )
    if level < len(fewer) * 0.8:
        return True
    top = max(lines[0].top for lines in sides)
    bottom = min(max(line.bottom for line in lines) for lines in sides)
    shared = group_lines(
        [word for word in [*left, *right] if top - 1 <= _middle(word) <= bottom + 1]
    )
    columns = columns_of(shared)
    return _are_full(shared, columns) or is_prose(shared, columns)


def _are_full(lines: list[Line], columns: list[tuple[float, float]]) -> bool:
    """Running text fills its column line after line; the cells of a table do not."""
    full = total = 0
    for x0, x1 in columns:
        parts = [
            words
            for line in lines
            if (words := [word for word in line.words if x0 - 1 <= word.x0 <= x1])
        ]
        if not parts or median(len(words) for words in parts) < 4:
            return False
        total += len(parts)
        full += sum(words[-1].x1 >= x0 + (x1 - x0) * 0.8 for words in parts)
    return len(columns) > 1 and full >= total * 0.7


def _only_markers(lines: list[Line]) -> bool:
    marked = sum(
        bool(BULLET.match(f"{line.text} x") or LETTERED.match(f"{line.text} "))
        and len(line.text) <= 6
        for line in lines
    )
    return marked >= len(lines) * 0.8


def _has_bullets(lines: list[Line]) -> bool:
    return sum(bool(BULLET.match(line.text)) for line in lines) >= max(
        2, len(lines) * 0.3
    )


def _next_row[T: Box](left: list[T], right: list[T], size: float) -> float | None:
    """Where a new row of blocks starts: titles side by side below an empty band."""
    items = sorted([*left, *right], key=lambda item: item.top)
    bottom = items[0].bottom
    for index, item in enumerate(items):
        if item.top - bottom >= size * 1.1:
            first = [
                [other for other in side if other.top >= item.top - 0.1]
                for side in (left, right)
            ]
            if index and all(
                _starts_with_title(side, item.top, size) for side in first
            ):
                return (bottom + item.top) / 2
        bottom = max(bottom, item.bottom)
    return None


def _starts_with_title(items: Sequence[Box], top: float, size: float) -> bool:
    words = [word for word in _words(items) if word.top <= top + size * 0.5]
    return bool(words) and all(word.bold or word.size >= size * 1.15 for word in words)
