"""Text that is opened for correction and saved again says exactly the same."""

import json

import pytest

from app.modules.knowledge.readers.__main__ import read
from app.modules.knowledge.readers.blocks import Block
from app.modules.knowledge.readers.editable import StoredText, to_markdown
from app.modules.knowledge.readers.markdown import read_markdown
from app.modules.knowledge.readers.pdf import read_pdf
from app.modules.knowledge.readers.sections import Section, build_sections
from scripts.vimo_eval.knowledge.layouts import FOLDER


def stored(sections: list[Section]) -> list[StoredText]:
    return [
        StoredText(item.headings, item.content, item.page_start, item.page_end)
        for item in sections
    ]


def reread(text: str) -> list[StoredText]:
    return [
        StoredText(
            item["headings"], item["content"], item["page_start"], item["page_end"]
        )
        for item in read("correction", "Handbook", text.encode())["sections"]
    ]


def test_text_that_looks_like_markdown_stays_as_it_was():
    lines = [
        "# 4 was repaired",
        "Total\n-----\n===",
        "```\n~~~",
        "Path C:\\_temp and \\* and \\\\server",
        "Use <!-- this --> and ![that](now)",
        "a | b\n--- | ---",
        "1) first\n2) second",
        "5 * 3 * 2 and snake_case_name",
    ]
    table = "| Item | Path |\n| --- | --- |\n| a \\| b | C:\\_x <!-- y --> |"
    sections = build_sections(
        "Handbook",
        [
            Block("heading", "**Loans**", 1),
            *(Block("text", line, page=2) for line in lines),
            Block("table", table, page=3, last_page=5),
            Block("heading", "Section C #", 4),
            Block("text", "After.", page=6),
        ],
    )
    text = to_markdown(stored(sections))
    assert reread(text) == stored(sections)
    assert to_markdown(reread(text)) == text


def test_pages_and_headings_are_marked_once():
    sections = [
        StoredText(["A"], "One.", 1, 1),
        StoredText(["A"], "Two.", 1, 1),
        StoredText(["A", "B"], "Three.", 2, 4),
        StoredText(["A"], "Four.", None, None),
        StoredText(["Names", "Pema"], "Pema", 5, 5),
        StoredText(["Names", "Pema"], "Pema", 5, 5),
    ]
    text = to_markdown(sections)
    assert text == (
        "<!-- page 1 -->\n\n# A\n\nOne.\n\nTwo.\n\n<!-- pages 2-4 -->\n\n## B\n\n"
        "Three.\n\n# A\n\nFour.\n\n<!-- page 5 -->\n\n# Names\n\n## Pema\n\n## Pema"
    )
    # What is added takes the pages of the text above it.
    added = reread(text.replace("Three.", "Three.\n\n## New part\n\nAdded."))
    assert StoredText(["A", "New part"], "Added.", 2, 4) in added


def test_page_markers_are_ordinary_comments_in_other_files():
    source = b"<!-- page 9 -->\n\nText. <!-- hidden -->\n\n<!-- never closed"
    blocks = read_markdown(source).blocks
    assert [(item.text, item.page) for item in blocks] == [
        ("Text.", None),
        ("<!-- never closed", None),
    ]


@pytest.mark.parametrize("name", sorted(path.stem for path in FOLDER.glob("*.pdf")))
def test_every_page_layout_survives(name):
    blocks = read_pdf((FOLDER / f"{name}.pdf").read_bytes()).blocks
    sections = stored(build_sections("Handbook", blocks))
    again = reread(to_markdown(sections))
    assert json.dumps(again) == json.dumps(sections)
