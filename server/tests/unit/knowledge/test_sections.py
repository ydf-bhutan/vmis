"""Splitting keeps headings, sentences and table rows together."""

from app.modules.knowledge.readers.blocks import Block
from app.modules.knowledge.readers.sections import (
    CONTENTS,
    MAX_CHUNK_CHARACTERS,
    MAX_SECTION_CHARACTERS,
    build_sections,
)


def heading(level, text):
    return Block("heading", text, level)


def test_sections_follow_the_heading_path():
    sections = build_sections(
        "Handbook",
        [
            heading(1, "HANDBOOK"),
            Block("text", "Welcome.", page=1),
            heading(2, "Reports"),
            heading(3, "Monthly"),
            Block("text", "Due on the 5th.", page=2),
            Block("text", "- one", page=2),
            Block("text", "- two", page=3),
            Block("text", "***"),
            heading(2, "Contacts"),
        ],
    )
    assert [(item.headings, item.content) for item in sections[:-1]] == [
        (["HANDBOOK"], "Welcome."),
        (["HANDBOOK", "Reports", "Monthly"], "Due on the 5th.\n\n- one\n- two"),
        # A heading without text still says something.
        (["HANDBOOK", "Contacts"], "Contacts"),
    ]
    assert (sections[1].page_start, sections[1].page_end) == (2, 3)
    # The title is not repeated when the first heading is the same.
    assert sections[1].chunks == [
        "Handbook > Reports > Monthly\nDue on the 5th.\n\n- one\n- two"
    ]
    assert sections[-1].headings == [CONTENTS]
    assert "  - Reports\n    - Monthly" in sections[-1].content


def test_a_long_table_repeats_its_column_names_in_every_part():
    rows = [f"| Item {number} | {number} days |" for number in range(400)]
    text = "\n".join(["| Item | Loan period |", "| --- | --- |", *rows])
    sections = build_sections("Guide", [heading(1, "Loans"), Block("table", text)])
    chunks = [chunk for item in sections for chunk in item.chunks]
    assert len(sections) > 1 and len(chunks) > len(sections)
    for chunk in chunks:
        assert chunk.startswith(
            "Guide > Loans\n| Item | Loan period |\n| --- | --- |\n"
        )
        assert len(chunk) <= MAX_CHUNK_CHARACTERS + len("Guide > Loans\n")
    for item in sections:
        assert item.headings == ["Loans"]
        assert len(item.content) <= MAX_SECTION_CHARACTERS
    found = [line for chunk in chunks for line in chunk.split("\n") if "Item " in line]
    assert [line for line in found if line != "| Item | Loan period |"] == rows


def test_long_text_is_split_between_sentences_and_nothing_is_lost():
    sentences = [
        f"Sentence number {number} explains one rule." for number in range(300)
    ]
    sections = build_sections("Rules", [Block("text", " ".join(sentences))])
    chunks = [
        chunk.removeprefix("Rules\n") for item in sections for chunk in item.chunks
    ]
    assert " ".join(chunks) == " ".join(sentences)
    assert all(chunk.endswith(".") for chunk in chunks)


def test_text_without_any_boundary_is_still_bounded():
    word = "x" * 9000
    wide = "| " + " | ".join(["long name"] * 400) + " |"
    sections = build_sections(
        "Odd", [Block("text", word), Block("table", f"{wide}\n| --- |\n{wide}")]
    )
    assert all(len(item.content) <= MAX_SECTION_CHARACTERS for item in sections)
    text = "".join(item.content.replace("\n", "") for item in sections)
    assert text.count("x") == 9000
    assert text.count("long") == text.count("name") == 800


def test_only_symbols_give_no_section():
    assert build_sections("Empty", [Block("text", "***"), Block("text", "—")]) == []


def test_a_title_and_its_second_line_are_one_heading():
    sections = build_sections(
        "Leaflet",
        [
            heading(6, "Our goal"),
            heading(6, "90 springs by 2040"),
            Block("text", "Every school has clean water."),
            heading(6, "Next steps"),
            Block("text", "Write to us."),
        ],
    )
    assert [(item.headings, item.content) for item in sections] == [
        (["Our goal: 90 springs by 2040"], "Every school has clean water."),
        # Text in between means the next title stands on its own.
        (["Next steps"], "Write to us."),
    ]
