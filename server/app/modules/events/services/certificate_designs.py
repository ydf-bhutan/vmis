"""Fixed certificate designs rendered from signed certificate facts.

Schema 2 certificates carry facts only. Layout, colours, fonts and logos live
here, so every certificate looks consistent and administrators only choose a
design and a few lines of text.
"""

from __future__ import annotations

import base64
import hashlib
import html
import math
import re
from datetime import date, datetime
from decimal import Decimal
from functools import cache
from io import BytesIO
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

import qrcode
from pydantic import BaseModel, ConfigDict, Field

CertificateKind = Literal["EVENT", "BADGE"]
CertificateDesign = Literal["CLASSIC", "MODERN", "FRETWORK"]

ISSUER = "Bhutan Youth Development Fund · Young Volunteers In Action"
INTRO = "This certifies that"
DESIGNS: tuple[CertificateDesign, ...] = ("CLASSIC", "MODERN", "FRETWORK")
TITLE_PRESETS = (
    "Certificate of Participation",
    "Certificate of Volunteer Service",
    "Certificate of Appreciation",
    "Certificate of Achievement",
    "Certificate of Recognition",
)
DEFAULT_TEXT: dict[CertificateKind, dict[str, str]] = {
    "EVENT": {
        "template_name": "Event participation",
        "title": "Certificate of Participation",
        "statement": "for volunteering with Young Volunteers In Action in",
    },
    "BADGE": {
        "template_name": "Badge recognition",
        "title": "Certificate of Recognition",
        "statement": "for earning the volunteer badge",
    },
}

_ASSETS = Path(__file__).resolve().parents[1] / "certificate_assets"
_LOGOS = {"ydf": "ydf-emblem.png", "yvia": "yvia-logo.png"}
_SERIF = "Georgia, 'Liberation Serif', 'DejaVu Serif', 'Times New Roman', serif"
_SANS = "'Helvetica Neue', Arial, 'Liberation Sans', 'DejaVu Sans', sans-serif"
_MONO = "'Courier New', 'Liberation Mono', 'DejaVu Sans Mono', monospace"
# Print-safe palette: each colour sits inside the coated CMYK gamut, so a
# printed certificate stays close to what is seen on screen. Chromium writes
# RGB PDFs; choosing in-gamut colours is what keeps the print faithful.
_SAFFRON = "#E36F1E"  # ~ C0 M65 Y95 K0, the brand orange
_RUST = "#8E3014"  # ~ C15 M85 Y100 K35
_GOLD = "#B4893A"  # ~ C25 M40 Y85 K10
_INK = "#231F20"  # ~ K100
_BODY = "#3A3431"
_MUTED = "#5E5853"
_PAPER = "#FBF6EC"
_TINT = "#FCEBDD"
# Nothing coloured or important sits in the outer 26 px (~7 mm): desktop
# printers cannot print to the paper's edge.
_MARGIN = 26


class CertificateSignatory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    title: str = Field(default="", max_length=80)
    # Private file holding the signature image, if any, and its SHA-256.
    file_id: str | None = None
    sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class CertificateDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_date: bool = True
    hours: bool = True
    event_type: bool = True


class CertificateFacts(BaseModel):
    """The signed content of a schema 2 certificate. No images or markup."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[2] = 2
    certificate_code: str
    kind: CertificateKind
    recipient_name: str
    title: str
    intro: str = INTRO
    statement: str
    event_title: str | None = None
    badge_name: str | None = None
    event_type_name: str | None = None
    event_start: datetime | None = None
    event_end: datetime | None = None
    timezone_name: str = "Asia/Thimphu"
    verified_hours: Decimal
    issued_at: datetime
    issuer: str = ISSUER
    signatories: list[CertificateSignatory] = Field(default_factory=list, max_length=2)
    details: CertificateDetails = Field(default_factory=CertificateDetails)
    design: CertificateDesign = "CLASSIC"
    template_version_id: str | None = None
    asset_digests: dict[str, str] = Field(default_factory=dict)

    @property
    def subject(self) -> str:
        return (self.badge_name if self.kind == "BADGE" else self.event_title) or ""


_PLACEHOLDER = re.compile(
    r"(?:\b(?:bearing|holding|with)\s+)?(?:\bCID\b\s*(?:No\.?|number)?\s*)?\{\{[^{}]*\}\}",
    re.IGNORECASE,
)


def strip_placeholders(text: str) -> str:
    """Remove old-editor merge fields such as ``bearing CID No. {{volunteer_cid}}``.

    The new designs add the volunteer's name, the event and the details
    themselves and never print a CID, so these fields would print literally.
    """
    # A comma right after a removed field would be left dangling.
    cleaned = re.sub(r"\x00\s*[,;]?", " ", _PLACEHOLDER.sub("\x00", text))
    cleaned = cleaned.replace("{{", "").replace("}}", "")
    return " ".join(cleaned.split()).strip(" ,;")


@cache
def logo_data(name: str) -> tuple[str, str]:
    """Return the logo's data URI and SHA-256, read once per process."""
    content = (_ASSETS / _LOGOS[name]).read_bytes()
    encoded = base64.b64encode(content).decode("ascii")
    return f"data:image/png;base64,{encoded}", hashlib.sha256(content).hexdigest()


def logo_digests() -> dict[str, str]:
    return {f"logo:{name}": logo_data(name)[1] for name in _LOGOS}


def _escape(value: str | None) -> str:
    return html.escape(value or "", quote=True)


def _local(value: datetime, timezone_name: str) -> date:
    try:
        return value.astimezone(ZoneInfo(timezone_name)).date()
    except (KeyError, ValueError):
        return value.date()


def long_date(value: date) -> str:
    return f"{value.day} {value:%B} {value.year}"


def date_range(start: datetime | None, end: datetime | None, timezone_name: str) -> str:
    if start is None:
        return ""
    first = _local(start, timezone_name)
    last = _local(end, timezone_name) if end else first
    if last <= first:
        return long_date(first)
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day}–{last.day} {first:%B} {first.year}"
    if first.year == last.year:
        return f"{first.day} {first:%B} – {last.day} {last:%B} {first.year}"
    return f"{long_date(first)} – {long_date(last)}"


def hours_text(value: Decimal) -> str:
    amount = Decimal(value).quantize(Decimal("0.01")).normalize()
    text = f"{amount:f}"
    return f"{text} verified hour{'' if amount == 1 else 's'}"


def detail_parts(facts: CertificateFacts) -> list[str]:
    parts = []
    if facts.kind == "EVENT":
        if facts.details.event_date:
            parts.append(
                date_range(facts.event_start, facts.event_end, facts.timezone_name)
            )
        if facts.details.event_type and facts.event_type_name:
            parts.append(facts.event_type_name)
    if facts.details.hours and Decimal(facts.verified_hours) > 0:
        parts.append(hours_text(facts.verified_hours))
    return [part for part in parts if part]


def detail_line(facts: CertificateFacts) -> str:
    return " · ".join(detail_parts(facts))


def qr_data(value: str) -> str:
    image = qrcode.make(value, border=1)
    output = BytesIO()
    image.save(output, format="PNG")
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _fit(text: str, largest: int, smallest: int, comfortable: int) -> int:
    """Shrink long single-line text so it stays on its line."""
    length = max(len(text), 1)
    if length <= comfortable:
        return largest
    return max(smallest, int(largest * comfortable / length))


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
def _classic_ornament() -> tuple[str, str, str, str]:
    band = 20
    across = 1123 - 2 * _MARGIN - 2 * band - 40
    down = 794 - 2 * _MARGIN - 2 * band - 40
    corner = _svg(
        76,
        76,
        f"<g transform='translate(38 38)'>{_rosette(34, _SAFFRON, 12, 5, 0.6)}</g>",
    )
    watermark = _svg(
        460,
        460,
        f"<g transform='translate(230 230)' opacity='0.09'>{_rosette(220, _GOLD, 24, 9, 0.7)}</g>",
    )
    return (
        _guilloche(across, band, _GOLD),
        _guilloche(down, band, _GOLD),
        corner,
        watermark,
    )


def _fret_corner() -> str:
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
        f"<path d='{d}' fill='none' stroke='{_RUST}' stroke-width='2.2' "
        "stroke-linecap='square' stroke-linejoin='miter'/>"
        for d in paths
    )
    accent = (
        f"<rect x='131' y='8' width='22' height='9' fill='{_SAFFRON}'/>"
        f"<rect x='8' y='131' width='9' height='22' fill='{_SAFFRON}'/>"
    )
    return _svg(306 * 0.72, 236 * 0.72, body + accent, "0 0 306 236")


@cache
def _seal(year: int) -> str:
    ring = (
        "<defs><path id='seal-ring' d='M75,75 m-55,0 a55,55 0 1,1 110,0 a55,55 0 1,1 -110,0'/></defs>"
        f"<g transform='translate(75 75)'>{_rosette(74, _GOLD, 36, 2, 0.5)}</g>"
        f"<circle cx='75' cy='75' r='64' fill='#fff' stroke='{_GOLD}' stroke-width='1.2'/>"
        f"<circle cx='75' cy='75' r='45' fill='{_RUST}'/>"
        f"<circle cx='75' cy='75' r='41' fill='none' stroke='{_GOLD}' stroke-width='1'/>"
        f"<text font-family=\"{_SANS}\" font-size='10.5' font-weight='700' fill='{_RUST}' dy='3'>"
        "<textPath href='#seal-ring' textLength='340'>"
        "Young Volunteers In Action ✦ Bhutan Youth Development Fund ✦</textPath></text>"
        f"<text x='75' y='71' text-anchor='middle' font-family=\"{_SERIF}\" font-size='13' fill='#fff'>Y-VIA</text>"
        f"<text x='75' y='90' text-anchor='middle' font-family=\"{_SERIF}\" font-size='19' "
        f"font-weight='700' fill='#fff'>{year}</text>"
    )
    return _svg(150, 150, ring)


@cache
def _facets() -> str:
    """The Modern panel: triangles in tints of the brand colours."""
    shades = (_SAFFRON, "#EA8640", "#D9621A", _RUST, "#B2461A", "#F09A5B")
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
def _dots() -> str:
    return _svg(
        150,
        110,
        "".join(
            f"<circle cx='{6 + c * 16}' cy='{6 + r * 16}' r='2.2' fill='{_SAFFRON}' opacity='.55'/>"
            for r in range(7)
            for c in range(9)
        ),
    )


# -------------------------------------------------------------- shared parts
def _signatories(
    facts: CertificateFacts, images: dict[str, str], font: str, rule: str
) -> str:
    blocks = []
    for signatory in facts.signatories:
        image = images.get(signatory.file_id or "")
        mark = (
            f'<img src="{_escape(image)}" alt="" class="sig-image">'
            if image
            else '<span class="sig-image"></span>'
        )
        blocks.append(
            '<div class="signatory">'
            f"{mark}"
            f'<span class="sig-rule" style="border-color:{rule}"></span>'
            f'<span class="sig-name" style="font-family:{font}">{_escape(signatory.name)}</span>'
            f'<span class="sig-title">{_escape(signatory.title)}</span>'
            "</div>"
        )
    return f'<div class="signatories">{"".join(blocks)}</div>'


def _verification(facts: CertificateFacts, url: str) -> str:
    host = url.split("://", 1)[-1].split("/", 1)[0]
    return (
        '<div class="verify">'
        f'<img src="{qr_data(url)}" alt="" class="qr">'
        '<div class="verify-text">'
        "<span>Certificate ID</span>"
        f'<span class="verify-code">{_escape(facts.certificate_code)}</span>'
        f"<span>Verify at {_escape(host)}/verify</span>"
        f"<span>Issued on {long_date(_local(facts.issued_at, facts.timezone_name))}</span>"
        "</div></div>"
    )


def _body_text(facts: CertificateFacts, details: str) -> str:
    return (
        f'<p class="intro">{_escape(facts.intro)}</p>'
        f'<p class="name">{_escape(facts.recipient_name)}</p>'
        f'<p class="statement">{_escape(facts.statement)}</p>'
        f'<p class="subject">{_escape(facts.subject)}</p>' + details
    )


_BASE_CSS = f"""
@page {{ size: A4 landscape; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; background: #ffffff; }}
body {{ width: 1123px; height: 794px; overflow: hidden; }}
.page {{ position: relative; width: 1123px; height: 794px; overflow: hidden; color: {_INK};
  print-color-adjust: exact; -webkit-print-color-adjust: exact; }}
p {{ margin: 0; }}
svg {{ display: block; }}
/* The Y-VIA mark wraps the emblem in a ring of lettering, so it is drawn
   larger than the solid YDF emblem; the two emblems then read as equal. */
.ydf {{ height: 78px; }}
.yvia {{ height: 100px; }}
.name {{ font-weight: 700; line-height: 1.15; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; max-width: 100%; }}
.subject {{ line-height: 1.25; overflow-wrap: anywhere; }}
.footer {{ position: absolute; display: flex; align-items: flex-end;
  justify-content: space-between; gap: 24px; }}
.verify {{ display: flex; align-items: center; gap: 12px; }}
.qr {{ width: 84px; height: 84px; image-rendering: pixelated; }}
.verify-text {{ display: flex; flex-direction: column; gap: 1px; white-space: nowrap;
  font: 11.5px/1.35 {_SANS}; color: {_MUTED}; }}
.verify-code {{ font: 700 14px/1.3 {_MONO}; color: {_INK}; letter-spacing: .05em; }}
.signatories {{ display: flex; align-items: flex-end; gap: 24px; }}
.signatory {{ display: flex; flex-direction: column; align-items: center; width: 190px;
  text-align: center; }}
/* Every signature fills the same box: small uploads are scaled up, large
   ones down. Blank margins are trimmed before the image reaches this page. */
.sig-image {{ display: block; width: 170px; height: 54px; object-fit: contain;
  object-position: center bottom; }}
.sig-rule {{ display: block; width: 100%; border-top: 1px solid; margin: 4px 0 6px; }}
.sig-name {{ font-size: 14.5px; font-weight: 700; color: {_INK}; }}
.sig-title {{ font: 11.5px/1.35 {_SANS}; color: {_MUTED}; }}
"""


def _classic(facts: CertificateFacts, url: str, images: dict[str, str]) -> str:
    ydf, yvia = logo_data("ydf")[0], logo_data("yvia")[0]
    across, down, corner, watermark = _classic_ornament()
    m, band = _MARGIN, 20
    name_size = _fit(facts.recipient_name, 46, 26, 26)
    subject_size = _fit(facts.subject, 24, 17, 56)
    details = detail_line(facts)
    css = f"""
.page {{ font-family: {_SERIF}; }}
.paper {{ position: absolute; inset: {m}px; background: {_PAPER}; border: 2px solid {_RUST}; }}
.paper::after {{ content: ''; position: absolute; inset: {band + 6}px; border: 1px solid {_GOLD}; }}
.band-x {{ position: absolute; left: {band + 20}px; }}
.band-y {{ position: absolute; top: {band + 20}px; width: {band}px; height: {794 - 2 * m - 2 * band - 40}px; }}
.band-y svg {{ transform-origin: 0 0; transform: rotate(90deg) translateY(-{band}px); }}
.corner {{ position: absolute; width: 76px; height: 76px; }}
.watermark {{ position: absolute; left: 50%; top: 52%; transform: translate(-50%, -50%); }}
.content {{ position: absolute; inset: 70px 100px 150px; display: flex; flex-direction: column;
  align-items: center; justify-content: center; text-align: center; gap: 10px; }}
.logos {{ display: flex; align-items: center; gap: 18px; }}
.logos i {{ width: 1px; height: 64px; background: {_GOLD}; }}
.issuer {{ font: 500 15px/1.4 {_SANS}; color: {_RUST}; }}
.title {{ font: 700 42px/1.1 {_SERIF}; margin-top: 2px; }}
.flourish {{ display: flex; align-items: center; gap: 10px; color: {_SAFFRON}; font-size: 14px; }}
.flourish i {{ width: 70px; height: 1px; background: {_SAFFRON}; }}
.intro {{ font: italic 18px {_SERIF}; color: {_MUTED}; }}
.name {{ font-family: {_SERIF}; font-size: {name_size}px; color: {_RUST}; padding: 0 40px 6px;
  border-bottom: 1px solid {_GOLD}; }}
.statement {{ font: 18px/1.45 {_SERIF}; color: {_BODY}; max-width: 720px; }}
.subject {{ font: 600 {subject_size}px {_SERIF}; max-width: 780px; }}
.details {{ font: 14px/1.4 {_SANS}; color: {_MUTED}; }}
.footer {{ left: 92px; right: 92px; bottom: 74px; }}
"""
    corners = "".join(
        f'<div class="corner" style="{position}">{corner}</div>'
        for position in (
            f"left:{m - 4}px;top:{m - 4}px",
            f"right:{m - 4}px;top:{m - 4}px",
            f"left:{m - 4}px;bottom:{m - 4}px",
            f"right:{m - 4}px;bottom:{m - 4}px",
        )
    )
    return _document(
        facts,
        css,
        '<div class="paper">'
        f'<div class="band-x" style="top:3px">{across}</div>'
        f'<div class="band-x" style="bottom:3px">{across}</div>'
        f'<div class="band-y" style="left:3px">{down}</div>'
        f'<div class="band-y" style="right:3px">{down}</div>'
        "</div>"
        f'{corners}<div class="watermark">{watermark}</div>'
        '<main class="content">'
        f'<div class="logos"><img class="ydf" src="{ydf}" alt="YDF emblem"><i></i>'
        f'<img class="yvia" src="{yvia}" alt="Young Volunteers In Action logo"></div>'
        f'<p class="issuer">{_escape(facts.issuer)}</p>'
        f'<p class="title">{_escape(facts.title)}</p>'
        '<div class="flourish"><i></i>&#10022;<i></i></div>'
        + _body_text(
            facts, f'<p class="details">{_escape(details)}</p>' if details else ""
        )
        + "</main>"
        f'<div class="footer">{_verification(facts, url)}'
        f"{_signatories(facts, images, _SERIF, _GOLD)}</div>",
    )


def _modern(facts: CertificateFacts, url: str, images: dict[str, str]) -> str:
    ydf, yvia = logo_data("ydf")[0], logo_data("yvia")[0]
    m = _MARGIN
    name_size = _fit(facts.recipient_name, 50, 28, 22)
    subject_size = _fit(facts.subject, 24, 17, 50)
    chips = "".join(f"<span>{_escape(part)}</span>" for part in detail_parts(facts))
    css = f"""
.page {{ font-family: {_SANS}; }}
.panel {{ position: absolute; left: {m}px; top: {m}px; bottom: {m}px; width: 270px;
  border-radius: 14px; overflow: hidden; background: {_RUST}; }}
.panel .facets {{ position: absolute; inset: 0; opacity: .9; }}
.panel .shade {{ position: absolute; inset: 0; background: linear-gradient(180deg,
  rgba(142,48,20,.15), rgba(142,48,20,.55) 70%, rgba(142,48,20,.85)); }}
.panel .stack {{ position: absolute; inset: 0; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 22px; }}
.disc {{ width: 132px; height: 132px; border-radius: 50%; background: #fff; display: flex;
  align-items: center; justify-content: center; box-shadow: 0 0 0 5px rgba(255,255,255,.35); }}
.disc .ydf {{ height: 94px; }}
.disc .yvia {{ height: 112px; }}
.motto {{ margin-top: 10px; font: 700 15px/1.55 {_SANS}; color: #fff; text-align: center; }}
.dots {{ position: absolute; right: 44px; top: 40px; }}
.accent {{ position: absolute; right: {m}px; bottom: {m}px; width: 220px; height: 10px;
  border-radius: 5px 0 0 5px; background: linear-gradient(90deg, {_GOLD}, {_SAFFRON}); }}
.content {{ position: absolute; left: 350px; right: 70px; top: 60px; bottom: 190px;
  display: flex; flex-direction: column; justify-content: center; gap: 12px; }}
.issuer {{ font: 600 15px/1.4 {_SANS}; color: {_SAFFRON}; }}
.title {{ font: 800 42px/1.08 {_SANS}; letter-spacing: -.01em; }}
.bar {{ width: 64px; height: 5px; border-radius: 3px; background: {_SAFFRON}; margin: 4px 0 8px; }}
.intro {{ font: italic 19px {_SERIF}; color: {_MUTED}; }}
.name {{ font-family: {_SERIF}; font-size: {name_size}px; }}
.statement {{ font: 18px/1.45 {_SANS}; color: {_BODY}; max-width: 640px; }}
.subject {{ font: 700 {subject_size}px {_SANS}; color: {_RUST}; max-width: 660px; }}
.details {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }}
.details span {{ font: 600 12.5px/1 {_SANS}; padding: 7px 12px; border-radius: 999px;
  background: {_TINT}; color: {_RUST}; }}
.footer {{ left: 350px; right: 70px; bottom: 62px; }}
.signatory {{ width: 175px; }}
.sig-image {{ width: 160px; }}
"""
    return _document(
        facts,
        css,
        f'<aside class="panel"><div class="facets">{_facets()}</div><div class="shade"></div>'
        '<div class="stack">'
        f'<div class="disc"><img class="ydf" src="{ydf}" alt="YDF emblem"></div>'
        f'<div class="disc"><img class="yvia" src="{yvia}" alt="Young Volunteers In Action logo"></div>'
        '<p class="motto">Be the change.<br>Lead with purpose.<br>Serve with heart.</p>'
        "</div></aside>"
        f'<div class="dots">{_dots()}</div>'
        '<main class="content">'
        f'<p class="issuer">{_escape(facts.issuer)}</p>'
        f'<p class="title">{_escape(facts.title)}</p><div class="bar"></div>'
        + _body_text(facts, f'<div class="details">{chips}</div>' if chips else "")
        + "</main>"
        f'<div class="footer">{_verification(facts, url)}'
        f"{_signatories(facts, images, _SERIF, _SAFFRON)}</div>"
        '<div class="accent"></div>',
    )


def _fretwork(facts: CertificateFacts, url: str, images: dict[str, str]) -> str:
    ydf, yvia = logo_data("ydf")[0], logo_data("yvia")[0]
    name_size = _fit(facts.recipient_name, 48, 26, 26)
    subject_size = _fit(facts.subject, 24, 17, 56)
    details = detail_line(facts)
    year = _local(facts.issued_at, facts.timezone_name).year
    corner = _fret_corner()
    inset = 30
    css = f"""
.page {{ font-family: {_SERIF}; }}
.fret {{ position: absolute; }}
.head {{ position: absolute; left: 150px; right: 150px; top: 94px; display: grid;
  grid-template-columns: 120px 1fr 120px; align-items: center; }}
.head .ydf {{ justify-self: start; height: 92px; }}
.head .yvia {{ justify-self: end; height: 116px; }}
.head .middle {{ text-align: center; }}
.issuer {{ font: 500 15px/1.4 {_SANS}; color: {_MUTED}; }}
.title {{ font: 700 40px/1.1 {_SERIF}; margin-top: 8px; }}
.title-mark {{ display: flex; justify-content: center; gap: 6px; margin-top: 12px; }}
.title-mark i {{ width: 9px; height: 9px; transform: rotate(45deg); background: {_SAFFRON}; }}
.title-mark i:nth-child(2) {{ background: {_GOLD}; }}
.content {{ position: absolute; left: 150px; right: 150px; top: 220px; bottom: 236px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; gap: 10px; }}
.intro {{ font: italic 18px {_SERIF}; color: {_MUTED}; }}
.name {{ font-family: {_SERIF}; font-size: {name_size}px; }}
.statement {{ font: 18px/1.45 {_SERIF}; color: {_BODY}; max-width: 720px; }}
.subject {{ font: 700 {subject_size}px {_SERIF}; color: {_RUST}; max-width: 780px; }}
.details {{ font: 14px/1.4 {_SANS}; color: {_MUTED}; }}
.footer {{ left: 150px; right: 150px; bottom: 96px; display: grid;
  grid-template-columns: 1fr auto 1fr; align-items: end; }}
.footer .seal {{ justify-self: center; margin-bottom: -6px; }}
.footer .signatories {{ justify-self: end; gap: 18px; }}
.signatory {{ width: 170px; }}
.sig-image {{ width: 155px; }}
"""
    corners = "".join(
        f'<div class="fret" style="{position};transform:{flip}">{corner}</div>'
        for position, flip in (
            (f"left:{inset}px;top:{inset}px", "none"),
            (f"right:{inset}px;top:{inset}px", "scaleX(-1)"),
            (f"left:{inset}px;bottom:{inset}px", "scaleY(-1)"),
            (f"right:{inset}px;bottom:{inset}px", "scale(-1,-1)"),
        )
    )
    return _document(
        facts,
        css,
        corners + '<header class="head">'
        f'<img class="ydf" src="{ydf}" alt="YDF emblem">'
        f'<div class="middle"><p class="issuer">{_escape(facts.issuer)}</p>'
        f'<p class="title">{_escape(facts.title)}</p>'
        '<div class="title-mark"><i></i><i></i><i></i></div></div>'
        f'<img class="yvia" src="{yvia}" alt="Young Volunteers In Action logo">'
        "</header>"
        '<main class="content">'
        + _body_text(
            facts, f'<p class="details">{_escape(details)}</p>' if details else ""
        )
        + "</main>"
        f'<div class="footer">{_verification(facts, url)}'
        f'<div class="seal">{_seal(year)}</div>'
        f"{_signatories(facts, images, _SERIF, _GOLD)}</div>",
    )


def _document(facts: CertificateFacts, css: str, body: str) -> str:
    title = f"{facts.title} – {facts.recipient_name}"
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f"<title>{_escape(title)}</title>"
        f'<meta name="author" content="{_escape(ISSUER)}">'
        f'<meta name="description" content="Certificate ID {_escape(facts.certificate_code)}">'
        f"<style>{_BASE_CSS}{css}</style></head>"
        f'<body><div class="page">{body}</div></body></html>'
    )


_RENDERERS = {"CLASSIC": _classic, "MODERN": _modern, "FRETWORK": _fretwork}


def render_certificate(
    facts: CertificateFacts,
    verification_url: str,
    signature_images: dict[str, str] | None = None,
) -> str:
    """Render self-contained HTML for one A4 landscape certificate."""
    renderer = _RENDERERS.get(facts.design, _classic)
    return renderer(facts, verification_url, signature_images or {})
