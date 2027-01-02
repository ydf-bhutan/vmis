"""PDF files keep their headings, tables and page numbers."""

import shutil

import pytest

from app.modules.knowledge.readers import pdf as reader
from app.modules.knowledge.readers.blocks import ReadError
from app.modules.knowledge.readers.pdf import read_pdf
from app.modules.knowledge.readers.scans import (
    ScanUnreadable,
    parse_words,
    scale_for,
)
from app.modules.knowledge.readers.sections import build_sections
from tests.support.pdf import grid, make_pdf, rows, scanned, text

XS = (60, 220, 340, 480)
LONG = "Volunteers ask their coordinator before they borrow any equipment."


def tables(result):
    return [block for block in result.blocks if block.kind == "table"]


def test_headings_paragraphs_and_lists():
    result = read_pdf(
        make_pdf(
            [
                text(60, 60, "Equipment guide", 20),
                text(60, 110, "1. Loans", 15),
                text(60, 140, "Projectors can be borrowed for two days when the"),
                text(60, 153, "cluster coordinator agrees."),
                text(60, 185, "Returning items", bold=True),
                text(60, 205, "• Clean the item."),
                text(60, 218, "• Report damage."),
                text(60, 250, LONG),
            ]
        )
    )
    assert [(block.kind, block.level, block.text) for block in result.blocks] == [
        ("heading", 1, "Equipment guide"),
        ("heading", 2, "1. Loans"),
        (
            "text",
            0,
            (
                "Projectors can be borrowed for two days when the cluster "
                "coordinator agrees."
            ),
        ),
        ("heading", 6, "Returning items"),
        ("text", 0, "- Clean the item."),
        ("text", 0, "- Report damage."),
        ("text", 0, LONG),
    ]
    assert result.warnings == {} and result.page_count == 1


def test_a_ruled_table_continues_on_the_next_page():
    first = [["Item", "Days", "Deposit"], ["Tent", "3", "900"], ["Rope", "14", "150"]]
    second = [["Item", "Days", "Deposit"], ["Camera", "4", "3,000"]]
    result = read_pdf(
        make_pdf(
            [
                text(60, 60, "Loans", 15),
                text(60, 90, LONG),
                grid(XS, (700, 720, 740, 760)),
                *rows(XS, 700, 20, first),
            ],
            [
                grid(XS, (60, 80, 100)),
                *rows(XS, 60, 20, second),
                text(60, 130, "Ask first."),
            ],
        )
    )
    (table,) = tables(result)
    assert table.text == (
        "| Item | Days | Deposit |\n| --- | --- | --- |\n| Tent | 3 | 900 |\n"
        "| Rope | 14 | 150 |\n| Camera | 4 | 3,000 |"
    )
    assert (table.page, table.last_page) == (1, 2)
    section = build_sections("Loans", result.blocks)[0]
    assert (section.page_start, section.page_end) == (1, 2)


def test_merged_cells_fill_every_row_and_column_they_cover():
    def line(x0, y0, x1, y1):
        return f"{x0} {842 - y0} m {x1} {842 - y1} l S"

    result = read_pdf(
        make_pdf(
            [
                text(60, 60, LONG),
                *(line(60, y, 480, y) for y in (100, 140, 180)),
                line(220, 120, 480, 120),
                line(220, 160, 480, 160),
                *(line(x, 100, x, 180) for x in (60, 220, 480)),
                line(340, 120, 340, 180),
                text(64, 112, "Region"),
                text(224, 104, "Office hours"),
                text(224, 124, "Weekday"),
                text(344, 124, "Saturday"),
                text(64, 152, "West"),
                text(224, 144, "09:00"),
                text(344, 144, "10:00"),
                text(224, 164, "17:00"),
                text(344, 164, "12:00"),
            ]
        )
    )
    assert tables(result)[0].text == (
        "| Region | Office hours: Weekday | Office hours: Saturday |\n"
        "| --- | --- | --- |\n| West | 09:00 | 10:00 |\n| West | 17:00 | 12:00 |"
    )


def test_a_table_without_lines_is_found_and_reported():
    values = [
        ["Distance", "Day", "Overnight"],
        ["Under 10 km", "0", "0"],
        ["10 to 49 km", "250", "900"],
        ["150 km or more", "700", "1,650"],
    ]
    page = [text(60, 60, LONG), *rows(XS, 100, 22, values), text(60, 210, LONG)]
    result = read_pdf(make_pdf(page))
    assert [block.kind for block in result.blocks] == ["text", "table", "text"]
    assert "| 150 km or more | 700 | 1,650 |" in result.blocks[1].text
    assert result.warnings == {"TABLES_WITHOUT_LINES": [1]}


def test_columns_of_running_text_are_read_one_after_the_other():
    page = []
    for row in range(6):
        page.append(text(60, 80 + row * 13, f"The first column talks about {row}"))
        page.append(text(320, 80 + row * 13, f"Another column explains who may {row}"))
    result = read_pdf(make_pdf(page))
    assert not tables(result)
    content = " ".join(block.text for block in result.blocks)
    assert content.rindex("The first column") < content.index("Another column")


def test_headers_footers_and_contents_lines_are_left_out():
    pages = [
        [
            text(60, 30, "Bhutan Youth Development Fund"),
            text(60, 200, f"Paragraph number {number} says something useful."),
            text(60, 220, "Loans ........................ 4") if number == 1 else "",
            text(290, 800, f"Page {number} of 3"),
        ]
        for number in (1, 2, 3)
    ]
    result = read_pdf(make_pdf(*pages))
    assert [block.text for block in result.blocks] == [
        f"Paragraph number {number} says something useful." for number in (1, 2, 3)
    ]
    assert [block.page for block in result.blocks] == [1, 2, 3]


def test_letters_spread_apart_by_a_design_are_words():
    spread = f"4 Tc {text(60, 60, 'Vision of our network')} 0 Tc"
    result = read_pdf(make_pdf([spread, text(60, 100, LONG)]))
    assert result.blocks[0].text == "Vision of our network"


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract is not installed")
def test_a_scanned_page_is_read_and_reported():
    page = [
        text(60, 80, "Reporting"),
        text(60, 110, LONG),
        text(60, 124, "Every report is due on the 5th day of the next month."),
    ]
    result = read_pdf(scanned(make_pdf(page)))
    assert result.warnings == {"SCANNED_PAGES": [1]}
    assert (result.blocks[0].kind, result.blocks[0].text) == ("heading", "Reporting")
    assert "due on the 5th day" in result.blocks[1].text


def test_a_scan_that_cannot_be_read_is_never_silent(monkeypatch):
    def unreadable(*_args):
        raise ScanUnreadable

    monkeypatch.setattr(reader, "read_scan", unreadable)
    picture = scanned(make_pdf([text(60, 80, LONG)]))
    with pytest.raises(ReadError) as error:
        read_pdf(picture)
    assert error.value.code == "UNREADABLE_SCAN"


def test_uncertain_words_and_lines_in_another_script_are_left_out():
    header = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\t"
        "height\tconf\ttext"
    )
    good = "5\t1\t1\t1\t1\t1\t100\t100\t80\t20\t95\tReports"
    more = "5\t1\t1\t1\t1\t2\t190\t100\t80\t20\t95\tdue"
    stamp = "5\t1\t2\t1\t1\t1\t100\t10\t80\t20\t12\tAAKR"
    assert [
        word.text for word in parse_words(f"{header}\n{good}\n{more}\n{stamp}", 1)
    ] == [
        "Reports",
        "due",
    ]
    with pytest.raises(ScanUnreadable):
        parse_words(f"{header}\n{stamp}", 1)
    # A poster is drawn smaller, so it cannot fill the memory.
    assert (scale_for(10000, 10000) * 10000) ** 2 <= 16_000_001


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (make_pdf([text(60, 60, LONG)], encrypt=True), "PASSWORD_PROTECTED"),
        (b"%PDF-1.4\nnothing useful", "DAMAGED_FILE"),
        (b"", "DAMAGED_FILE"),
        (make_pdf(*[[text(60, 60, "x")]] * 301), "TOO_LARGE"),
    ],
    ids=["password", "damaged", "empty", "pages"],
)
def test_files_that_cannot_be_read_say_why(content, code):
    with pytest.raises(ReadError) as error:
        read_pdf(content)
    assert error.value.code == code


def filled_form(field: bytes) -> bytes:
    """One page with a label and one text field that holds a value."""
    label = b"BT /F 12 Tf 50 300 Td (Name of the volunteer) Tj ET"
    value = b"BT /F 12 Tf 2 5 Td (Karma Dorji) Tj ET"
    font = b"<</Font<</F 4 0 R>>>>"
    objects = [
        b"<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[5 0 R]/DR%s>>>>" % font,
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 400 400]/Resources%s"
        b"/Contents 6 0 R/Annots[5 0 R]>>" % font,
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        b"<</Type/Annot/Subtype/Widget/FT/Tx/T(name)/V(Karma Dorji)/DA(/F 12 Tf)"
        b"/Rect[180 295 380 315]/P 3 0 R%s>>" % field,
        b"<</Length %d>>stream\n%s\nendstream" % (len(label), label),
        b"<</Type/XObject/Subtype/Form/BBox[0 0 200 20]/Resources%s/Length %d>>"
        b"stream\n%s\nendstream" % (font, len(value), value),
    ]
    content, offsets = b"%PDF-1.4\n", []
    for number, item in enumerate(objects, start=1):
        offsets.append(len(content))
        content += b"%d 0 obj\n%s\nendobj\n" % (number, item)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return (
        content
        + b"xref\n0 8\n0000000000 65535 f \n"
        + table
        + b"trailer<</Size 8/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % len(content)
    )


@pytest.mark.parametrize(
    ("field", "text"),
    [
        (b"/F 4/AP<</N 7 0 R>>", "Name of the volunteer Karma Dorji"),
        # Some programs store the value without a picture of it.
        (b"/F 4", "Name of the volunteer Karma Dorji"),
        # A hidden field is not shown to people either.
        (b"/F 2/AP<</N 7 0 R>>", "Name of the volunteer"),
    ],
)
def test_values_typed_into_a_form_are_read(field, text):
    result = read_pdf(filled_form(field))
    assert " ".join(block.text for block in result.blocks) == text
