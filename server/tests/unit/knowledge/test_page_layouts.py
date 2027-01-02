"""Pages in many layouts are read in the right order, without losing a word.

The files and their correct reading are made by scripts/vimo_eval/knowledge/layouts.py.
"""

import io
import shutil

import pypdfium2
import pytest
from PIL import Image

from app.modules.knowledge.readers.pdf import read_pdf
from scripts.vimo_eval.knowledge.layouts import FOLDER, check, normal
from tests.support.pdf import make_pdf, scanned, text

NAMES = sorted(path.stem for path in FOLDER.glob("*.pdf"))
needs_tesseract = pytest.mark.skipif(
    not shutil.which("tesseract"), reason="Tesseract is not installed"
)
LONG = "Volunteers ask their coordinator before they borrow any equipment."


def test_every_layout_has_a_file():
    assert len(NAMES) == 24


@pytest.mark.parametrize("name", NAMES)
def test_a_layout_is_read_completely_and_in_order(name):
    counts, wrong = check(name)
    assert wrong == []
    assert counts["words"][1]


def test_reading_columns_is_reported_for_checking():
    faq = read_pdf((FOLDER / "faq.pdf").read_bytes())
    assert faq.warnings == {"SEVERAL_COLUMNS": [1]}
    plain = read_pdf((FOLDER / "single_column.pdf").read_bytes())
    assert plain.warnings == {}


def test_a_word_cut_at_a_line_end_is_whole_again():
    result = read_pdf(
        make_pdf(
            [
                text(
                    60,
                    60,
                    "The environment club and every well-known group met. The envi-",
                ),
                text(60, 73, "ronment prize went to a well-"),
                text(60, 86, "known school and the strate -"),
                text(60, 99, "gic plan was agreed."),
            ]
        )
    )
    assert result.blocks[0].text == (
        "The environment club and every well-known group met. The environment prize "
        "went to a well-known school and the strategic plan was agreed."
    )


def test_parts_of_a_drawing_are_not_bullets():
    def dot(x, y):
        return f"{x} {842 - y} 3 3 re f"

    lines = [text(80, 60 + step * 20, f"{LONG} {step}") for step in range(3)]
    level = [dot(70, 67 + step * 20) for step in range(3)]
    result = read_pdf(make_pdf([*lines, *level]))
    assert [block.text[:4] for block in result.blocks] == ["- Vo"] * 3
    uneven = [dot(70, 67 + step * 23) for step in range(3)]
    result = read_pdf(make_pdf([*lines, *uneven]))
    assert not any(block.text.startswith("- ") for block in result.blocks)


@needs_tesseract
@pytest.mark.parametrize("turn", [90, 180, 270])
def test_a_page_scanned_on_its_side_is_read(turn):
    lines = [text(60, 80 + 16 * row, LONG) for row in range(12)]
    document = pypdfium2.PdfDocument(scanned(make_pdf(lines)))
    picture = document[0].render(scale=150 / 72).to_pil()
    document.close()
    output = io.BytesIO()
    picture.rotate(turn, expand=True).save(output, "PDF", resolution=150)
    result = read_pdf(output.getvalue())
    assert result.warnings == {"SCANNED_PAGES": [1]}
    assert normal(LONG) in normal(" ".join(block.text for block in result.blocks))


def _with_picture(picture: Image.Image, page: list[str]) -> bytes:
    width, height = 400, 130
    document = pypdfium2.PdfDocument(make_pdf(page))
    try:
        image = pypdfium2.PdfImage.new(document)
        image.set_bitmap(pypdfium2.PdfBitmap.from_pil(picture))
        image.set_matrix(pypdfium2.PdfMatrix().scale(width, height).translate(60, 300))
        sheet = document[0]
        sheet.insert_obj(image)
        sheet.gen_content()
        output = io.BytesIO()
        document.save(output)
        return output.getvalue()
    finally:
        document.close()


@needs_tesseract
def test_words_inside_a_picture_are_read_after_the_text():
    words = scanned(make_pdf([text(60, 60, "Bring water and strong shoes", 30)]))
    source = pypdfium2.PdfDocument(words)
    notice = source[0].render(scale=2).to_pil().convert("RGB").crop((60, 60, 1060, 260))
    source.close()
    page = [text(60, 60, LONG), text(60, 80, LONG)]
    result = read_pdf(_with_picture(notice, page))
    assert result.warnings == {"PICTURE_TEXT": [1]}
    assert normal(result.blocks[-1].text) == "bring water and strong shoes"
    plain = read_pdf(_with_picture(Image.new("RGB", (400, 130), "green"), page))
    assert plain.warnings == {"IMAGES_SKIPPED": [1]}
    assert len(plain.blocks) == 1
