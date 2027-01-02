"""Small PDF files written by hand, so tests need no design tool or real document."""

import io
from collections.abc import Sequence

import pypdfium2

WIDTH, HEIGHT = 595, 842


def text(
    x: float, y: float, value: str, size: float = 11, *, bold: bool = False
) -> str:
    """Text whose top is y points below the top of the page."""
    value = value.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    font = "F2" if bold else "F1"
    return f"BT /{font} {size} Tf {x} {HEIGHT - y - size} Td ({value}) Tj ET"


def grid(xs: Sequence[float], ys: Sequence[float]) -> str:
    """Every line of a table."""
    down = [f"{x} {HEIGHT - ys[0]} m {x} {HEIGHT - ys[-1]} l S" for x in xs]
    across = [f"{xs[0]} {HEIGHT - y} m {xs[-1]} {HEIGHT - y} l S" for y in ys]
    return "\n".join([*down, *across])


def rows(
    xs: Sequence[float], y: float, step: float, values: Sequence[Sequence[str]]
) -> list[str]:
    return [
        text(x + 4, y + row * step + 4, value)
        for row, cells in enumerate(values)
        for x, value in zip(xs, cells, strict=False)
        if value
    ]


def make_pdf(*pages: Sequence[str], encrypt: bool = False) -> bytes:
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",
        (
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/Encoding /WinAnsiEncoding >>"
        ),
        (
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
            b"/Encoding /WinAnsiEncoding >>"
        ),
    ]
    kids = []
    for page in pages:
        stream = "\n".join(page).encode("cp1252")
        objects.append(
            b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream)
        )
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R "
            b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>"
            % (WIDTH, HEIGHT, len(objects))
        )
        kids.append(b"%d 0 R" % len(objects))
    objects[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(kids),
        len(kids),
    )
    trailer = b"/Root 1 0 R"
    if encrypt:
        objects.append(
            b"<< /Filter /Standard /V 1 /R 2 /P -4 /O <%s> /U <%s> >>"
            % (b"11" * 32, b"22" * 32)
        )
        trailer += b" /Encrypt %d 0 R /ID [<00> <00>]" % len(objects)
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, value in enumerate(objects, start=1):
        offsets.append(len(output))
        output += b"%d 0 obj\n%s\nendobj\n" % (number, value)
    start = len(output)
    output += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    output += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    output += b"trailer\n<< /Size %d %s >>\nstartxref\n%d\n%%%%EOF" % (
        len(objects) + 1,
        trailer,
        start,
    )
    return bytes(output)


def scanned(content: bytes) -> bytes:
    """The same pages as pictures, as a scanner would save them."""
    document = pypdfium2.PdfDocument(content)
    try:
        pictures = [
            page.render(scale=150 / 72).to_pil().convert("L") for page in document
        ]
    finally:
        document.close()
    output = io.BytesIO()
    pictures[0].save(
        output, "PDF", resolution=150, save_all=True, append_images=pictures[1:]
    )
    return output.getvalue()
