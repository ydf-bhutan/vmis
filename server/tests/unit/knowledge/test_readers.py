"""Markdown and Word files become the headings, text and tables a person sees."""

import io
import time
import zipfile

import pytest

from app.modules.knowledge.readers.blocks import ReadError, heading_level
from app.modules.knowledge.readers.markdown import read_markdown
from app.modules.knowledge.readers.word import read_word
from tests.support.word_files import cell, paragraph, table, word


def outline(result):
    return [
        (block.kind, block.level, block.text)
        if block.level
        else (block.kind, block.text)
        for block in result.blocks
    ]


def test_markdown_headings_lists_and_tables():
    source = """---
title: hidden
---
# **Handbook**

Setext title
------------
First line
second line

- one
- two

| Item | Days |
|:-----|-----:|
| Rope \\| cord | 14 |
Item | not a table

```
# not a heading
```
<!-- a private note -->
## Closing ##
Text with an image ![Our logo](logo.png).
"""
    result = read_markdown(source.encode())
    assert outline(result) == [
        ("heading", 1, "Handbook"),
        ("heading", 2, "Setext title"),
        ("text", "First line\nsecond line"),
        ("text", "- one\n- two"),
        (
            "table",
            "| Item | Days |\n| --- | --- |\n| Rope \\| cord | 14 |\n| Item | not a table |",
        ),
        ("text", "# not a heading"),
        ("heading", 2, "Closing"),
        ("text", "Text with an image Our logo."),
    ]
    assert result.warnings == {"IMAGES_SKIPPED": []}


def test_markdown_escapes_and_images_are_read_as_their_text():
    source = (
        b"# 4 \\# 5\n\nRoom \\[2\\] and 3 \\* 4 ![Map](a_(1).png) \\![kept](b)\n\n"
        b"| a \\| b | \\*c |\n| --- | --- |\n\n```\nC:\\_raw\n```"
    )
    assert outline(read_markdown(source)) == [
        ("heading", 1, "4 # 5"),
        ("text", "Room [2] and 3 * 4 Map ![kept](b)"),
        ("table", "| a \\| b | *c |\n| --- | --- |"),
        ("text", "C:\\_raw"),
    ]


def test_marks_that_are_never_closed_do_not_slow_the_reader_down():
    started = time.monotonic()
    for text in ("<!--", "![", "![a]("):
        read_markdown((text * 100_000).encode())
    assert time.monotonic() - started < 5


def test_markdown_rules_and_unclosed_fences_do_not_lose_text():
    result = read_markdown(b"Before\n\n---\n\nAfter\n\n```\nstill here")
    assert [block.text for block in result.blocks] == [
        "Before",
        "---",
        "After",
        "still here",
    ]
    with pytest.raises(ReadError, match="UNREADABLE_TEXT"):
        read_markdown(b"\xff\xfe\x00bad")


def test_word_headings_from_styles_numbers_and_bold_lines():
    result = read_word(
        word(
            paragraph("Handbook", style="Heading1"),
            paragraph("Own", style="Own"),
            paragraph("Loop", style="LoopA"),
            paragraph("3. Reporting Protocols"),
            paragraph("4.2 Reporting tools"),
            paragraph("Personal qualities", bold=True),
            paragraph("A bold sentence that ends here.", bold=True),
            paragraph("24 hours"),
            paragraph("Submit reports", listed=True, bold=True),
            paragraph("   "),
        )
    )
    assert outline(result) == [
        ("heading", 1, "Handbook"),
        ("heading", 2, "Own"),
        ("text", "Loop"),
        ("heading", 1, "3. Reporting Protocols"),
        ("heading", 2, "4.2 Reporting tools"),
        ("heading", 6, "Personal qualities"),
        ("text", "A bold sentence that ends here."),
        ("text", "24 hours"),
        ("text", "- Submit reports"),
    ]


def test_word_tables_repeat_merged_cells():
    result = read_word(
        word(
            table(
                [cell("Region", merge="start"), cell("Office hours", span=2)],
                [cell("", merge="more"), "Weekday", "Saturday"],
                ["West", "09:00", "Closed | noon"],
            )
        )
    )
    assert outline(result) == [
        (
            "table",
            "| Region | Office hours | Office hours |\n| --- | --- | --- |\n| Region | Weekday | Saturday |\n| West | 09:00 | Closed \\| noon |",
        )
    ]


def test_word_layout_tables_and_deleted_text():
    deleted = "<w:p><w:del><w:r><w:delText>gone</w:delText></w:r></w:del></w:p>"
    inserted = "<w:p><w:ins><w:r><w:t>kept</w:t></w:r></w:ins></w:p>"
    wrapped = f"<w:sdt><w:sdtContent>{paragraph('Cover')}</w:sdtContent></w:sdt>"
    result = read_word(
        word(deleted, inserted, wrapped, table(["A box around one paragraph"]))
    )
    assert [block.text for block in result.blocks] == [
        "kept",
        "Cover",
        "A box around one paragraph",
    ]


def test_damaged_and_hostile_word_files_are_refused():
    entity = (
        '<!DOCTYPE d [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;">]><d>&b;</d>'
    )
    hostile = io.BytesIO()
    with zipfile.ZipFile(hostile, "w") as archive:
        archive.writestr("word/document.xml", entity)
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b" " * (41 * 1024**2))
    assert len(bomb.getvalue()) < 100_000
    for content, code in (
        (b"PK\x03\x04 broken", "DAMAGED_FILE"),
        (hostile.getvalue(), "DAMAGED_FILE"),
        (bomb.getvalue(), "TOO_LARGE"),
        (word(styles=None).replace(b"document.xml", b"different.xm"), "DAMAGED_FILE"),
    ):
        with pytest.raises(ReadError) as error:
            read_word(content)
        assert error.value.code == code


@pytest.mark.parametrize(
    ("line", "level"),
    [
        ("3. Reporting", 1),
        ("4.2 Tools", 2),
        ("7.Opportunities", 1),
        ("Part 2: Joining", 1),
        ("Annexure 1. Code of conduct", 1),
        ("24 hours", None),
        ("2023 report", None),
        ("1. Submit the form to your coordinator.", None),
        ("3. " + "long " * 30, None),
        ("5th of every month", None),
    ],
)
def test_numbered_titles(line, level):
    assert heading_level(line) == level
