"""Certificate colours, logos and ornaments."""

import base64
import hashlib
import math
from functools import cache
from io import BytesIO
from pathlib import Path

import qrcode

_ASSETS = Path(__file__).resolve().parents[1] / "certificate_assets"


_LOGOS = {"ydf": "ydf-emblem.png", "yvia": "yvia-logo.png"}


SERIF = "Georgia, 'Liberation Serif', 'DejaVu Serif', 'Times New Roman', serif"


SANS = "'Helvetica Neue', Arial, 'Liberation Sans', 'DejaVu Sans', sans-serif"


MONO = "'Courier New', 'Liberation Mono', 'DejaVu Sans Mono', monospace"


# Print-safe palette: each colour sits inside the coated CMYK gamut, so a
# printed certificate stays close to what is seen on screen. Chromium writes
# RGB PDFs; choosing in-gamut colours is what keeps the print faithful.
SAFFRON = "#E36F1E"  # ~ C0 M65 Y95 K0, the brand orange


RUST = "#8E3014"  # ~ C15 M85 Y100 K35


GOLD = "#B4893A"  # ~ C25 M40 Y85 K10


INK = "#231F20"  # ~ K100


BODY = "#3A3431"


MUTED = "#5E5853"


PAPER = "#FBF6EC"


TINT = "#FCEBDD"


# Nothing coloured or important sits in the outer 26 px (~7 mm): desktop
# printers cannot print to the paper's edge.
MARGIN = 26


@cache
def logo_data(name: str) -> tuple[str, str]:
    """Return the logo's data URI and SHA-256, read once per process."""
    content = (_ASSETS / _LOGOS[name]).read_bytes()
    encoded = base64.b64encode(content).decode("ascii")
    return f"data:image/png;base64,{encoded}", hashlib.sha256(content).hexdigest()


def logo_digests() -> dict[str, str]:
    return {f"logo:{name}": logo_data(name)[1] for name in _LOGOS}


def qr_data(value: str) -> str:
    image = qrcode.make(value, border=1)
    output = BytesIO()
    image.save(output, format="PNG")
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


# ------------------------------------------------------------------ ornament
def _svg(width: float, height: float, body: str, view: str | None = None) -> str:
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{width:g}' height='{height:g}' "
        f"viewBox='{view or f'0 0 {width:g} {height:g}'}' aria-hidden='true'>{body}</svg>"
    )


def _guilloche(width: float, height: float, colour: str, lines: int = 7) -> str:
    """Interlaced sine waves, the fine line work used on banknotes."""
    paths = []
    steps = int(width / 2)
    for k in range(lines):
        phase = k * math.pi / lines
        points = " ".join(
            f"{x:.1f},{height / 2 + (height / 2 - 1.5) * math.sin(x / 9 + phase) * math.cos(x / 61):.2f}"
            for x in (i * width / steps for i in range(steps + 1))
        )
        paths.append(
            f"<polyline points='{points}' fill='none' stroke='{colour}' stroke-width='0.55'/>"
        )
    return _svg(width, height, "".join(paths))


def _rosette(radius: float, colour: str, petals: int, loops: int, width: float) -> str:
    """Spirograph rosette drawn from fine strokes, centred on the origin."""
    out = []
    for loop in range(loops):
        ring = radius * (0.55 + 0.45 * loop / max(loops - 1, 1))
        points = " ".join(
            f"{r * math.cos(t):.2f},{r * math.sin(t):.2f}"
            for t, r in (
                (
                    i / 720 * 2 * math.pi,
                    ring
                    * (0.78 + 0.22 * math.cos(petals * i / 720 * 2 * math.pi + loop)),
                )
                for i in range(721)
            )
        )
        out.append(
            f"<polyline points='{points}' fill='none' stroke='{colour}' stroke-width='{width}'/>"
        )
    return "".join(out)


@cache
def classic_ornament() -> tuple[str, str, str, str]:
    band = 20
    across = 1123 - 2 * MARGIN - 2 * band - 40
    down = 794 - 2 * MARGIN - 2 * band - 40
    corner = _svg(
        76,
        76,
        f"<g transform='translate(38 38)'>{_rosette(34, SAFFRON, 12, 5, 0.6)}</g>",
    )
    watermark = _svg(
        460,
        460,
        f"<g transform='translate(230 230)' opacity='0.09'>{_rosette(220, GOLD, 24, 9, 0.7)}</g>",
    )
    return (
        _guilloche(across, band, GOLD),
        _guilloche(down, band, GOLD),
        corner,
        watermark,
    )


def fret_corner() -> str:
    """Key-fret corner: a squared spiral with double rules that step through
    a notch before ending in a hook. Drawn at 72 % of its 306 x 236 grid."""
    paths = (
        "M4,4 H130 V20 H156 V4 H300 V14 H290",
        "M4,4 V130 H20 V156 H4 V230 H14 V220",
        "M12,12 H122 M164,12 H286",
        "M12,12 V122 M12,164 V214",
        "M22,86 V22 H86 V70 H38 V38 H70 V54 H54",
        "M30,96 H96 V30",
    )
    body = "".join(
        f"<path d='{d}' fill='none' stroke='{RUST}' stroke-width='2.2' "
        "stroke-linecap='square' stroke-linejoin='miter'/>"
        for d in paths
    )
    accent = (
        f"<rect x='131' y='8' width='22' height='9' fill='{SAFFRON}'/>"
        f"<rect x='8' y='131' width='9' height='22' fill='{SAFFRON}'/>"
    )
    return _svg(306 * 0.72, 236 * 0.72, body + accent, "0 0 306 236")


@cache
def seal(year: int) -> str:
    ring = (
        "<defs><path id='seal-ring' d='M75,75 m-55,0 a55,55 0 1,1 110,0 a55,55 0 1,1 -110,0'/></defs>"
        f"<g transform='translate(75 75)'>{_rosette(74, GOLD, 36, 2, 0.5)}</g>"
        f"<circle cx='75' cy='75' r='64' fill='#fff' stroke='{GOLD}' stroke-width='1.2'/>"
        f"<circle cx='75' cy='75' r='45' fill='{RUST}'/>"
        f"<circle cx='75' cy='75' r='41' fill='none' stroke='{GOLD}' stroke-width='1'/>"
        f"<text font-family=\"{SANS}\" font-size='10.5' font-weight='700' fill='{RUST}' dy='3'>"
        "<textPath href='#seal-ring' textLength='340'>"
        "Young Volunteers In Action ✦ Bhutan Youth Development Fund ✦</textPath></text>"
        f"<text x='75' y='71' text-anchor='middle' font-family=\"{SERIF}\" font-size='13' fill='#fff'>Y-VIA</text>"
        f"<text x='75' y='90' text-anchor='middle' font-family=\"{SERIF}\" font-size='19' "
        f"font-weight='700' fill='#fff'>{year}</text>"
    )
    return _svg(150, 150, ring)


@cache
def facets() -> str:
    """The Modern panel: triangles in tints of the brand colours."""
    shades = (SAFFRON, "#EA8640", "#D9621A", RUST, "#B2461A", "#F09A5B")
    size, cols, rows = 54, 6, 14
    shapes = []
    for r in range(rows):
        for c in range(cols):
            x, y = c * size, r * size
            a = shades[(r * 3 + c * 5) % len(shades)]
            b = shades[(r * 5 + c * 2 + 1) % len(shades)]
            if (r + c) % 2:
                first = f"{x},{y} {x + size},{y} {x},{y + size}"
                second = f"{x + size},{y} {x + size},{y + size} {x},{y + size}"
            else:
                first = f"{x},{y} {x + size},{y + size} {x},{y + size}"
                second = f"{x},{y} {x + size},{y} {x + size},{y + size}"
            shapes.append(f"<polygon points='{first}' fill='{a}'/>")
            shapes.append(f"<polygon points='{second}' fill='{b}'/>")
    return _svg(cols * size, rows * size, "".join(shapes))


@cache
def dots() -> str:
    return _svg(
        150,
        110,
        "".join(
            f"<circle cx='{6 + c * 16}' cy='{6 + r * 16}' r='2.2' fill='{SAFFRON}' opacity='.55'/>"
            for r in range(7)
            for c in range(9)
        ),
    )
