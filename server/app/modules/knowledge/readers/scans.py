"""Read a page that is only a picture, with Tesseract."""

import csv
import io
import math
import os
import shutil
import subprocess
from statistics import mean, median

from app.modules.knowledge.readers.page_layout import Word

DPI = 200
MAX_PIXELS = 16_000_000
SECONDS = 90
# Below this average certainty the words are mostly wrong.
MIN_CONFIDENCE = 55


class ScanUnreadable(Exception):
    """The page has no words that can be trusted."""


def scale_for(width: float, height: float) -> float:
    """200 dots per inch, or less for a very large page."""
    return min(DPI / 72, math.sqrt(MAX_PIXELS / max(width * height, 1)))


def read_scan(picture: bytes, scale: float) -> list[Word]:
    program = shutil.which("tesseract")
    if program is None:
        raise ScanUnreadable
    try:
        output = subprocess.run(
            [program, "-", "-", "--psm", "3", "-l", "eng", "tsv"],
            input=picture,
            capture_output=True,
            timeout=SECONDS,
            check=True,
            # One thread keeps its memory small and predictable.
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        ).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        raise ScanUnreadable from None
    return parse_words(output, scale)


def parse_words(output: str, scale: float) -> list[Word]:
    lines: dict[tuple[str, ...], list[Word]] = {}
    confidence: dict[tuple[str, ...], list[float]] = {}
    for row in csv.DictReader(
        io.StringIO(output), delimiter="\t", quoting=csv.QUOTE_NONE
    ):
        text = (row.get("text") or "").strip()
        if row["level"] != "5" or not text:
            continue
        certain = float(row["conf"])
        key = (row["block_num"], row["par_num"], row["line_num"])
        if any(character.isalnum() for character in text):
            confidence.setdefault(key, []).append(certain)
        elif certain < MIN_CONFIDENCE:
            # Specks and lines on the paper.
            continue
        left, top, width, height = (
            float(row[name]) / scale for name in ("left", "top", "width", "height")
        )
        lines.setdefault(key, []).append(
            Word(text, left, left + width, top, top + height, height)
        )
    every = [value for values in confidence.values() for value in values]
    if not every or mean(every) < MIN_CONFIDENCE:
        raise ScanUnreadable
    # A line in another script or a stamp is misread as a whole; leave it out.
    return _straighten(
        [
            words
            for key, words in lines.items()
            if key in confidence and mean(confidence[key]) >= MIN_CONFIDENCE
        ]
    )


def _straighten(lines: list[list[Word]]) -> list[Word]:
    """Level a page scanned at a slight angle, and give every word one height."""
    slopes = [
        (line[-1].bottom - line[0].bottom) / (line[-1].x0 - line[0].x0)
        for line in lines
        if len(line) >= 5 and line[-1].x0 > line[0].x0
    ]
    slope = median(slopes) if slopes else 0.0
    size = median(word.size for line in lines for word in line)
    result = []
    for line in lines:
        bottom = median(word.bottom - slope * word.x0 for word in line)
        for word in line:
            # Letters without tails would otherwise sit on different lines.
            word.bottom, word.top, word.size = bottom, bottom - size, size
            result.append(word)
    return result
