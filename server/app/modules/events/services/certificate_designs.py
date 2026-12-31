"""Fixed certificate designs rendered from signed certificate facts.

Schema 2 certificates carry facts only. Layout, colours, fonts and logos live
here, so every certificate looks consistent and administrators only choose a
design and a few lines of text."""

import html

from app.modules.events.schemas.certificate_facts import (
    ISSUER,
    CertificateDesign,
    CertificateFacts,
    CertificateKind,
)
from app.modules.events.services.certificate_artwork import (
    BODY,
    GOLD,
    INK,
    MARGIN,
    MONO,
    MUTED,
    PAPER,
    RUST,
    SAFFRON,
    SANS,
    SERIF,
    TINT,
    classic_ornament,
    dots,
    facets,
    fret_corner,
    logo_data,
    qr_data,
    seal,
)
from app.modules.events.services.certificate_facts import (
    detail_line,
    detail_parts,
    local,
    long_date,
)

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
        "statement": "in recognition of their volunteer service at",
    },
    "BADGE": {
        "template_name": "Badge recognition",
        "title": "Certificate of Recognition",
        "statement": "for earning the volunteer badge",
    },
}


def _escape(value: str | None) -> str:
    return html.escape(value or "", quote=True)


def _fit(text: str, largest: int, smallest: int, comfortable: int) -> int:
    """Shrink long single-line text so it stays on its line."""
    length = max(len(text), 1)
    if length <= comfortable:
        return largest
    return max(smallest, int(largest * comfortable / length))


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
        f"<span>Issued on {long_date(local(facts.issued_at, facts.timezone_name))}</span>"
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
.page {{ position: relative; width: 1123px; height: 794px; overflow: hidden; color: {INK};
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
  font: 11.5px/1.35 {SANS}; color: {MUTED}; }}
.verify-code {{ font: 700 14px/1.3 {MONO}; color: {INK}; letter-spacing: .05em; }}
.signatories {{ display: flex; align-items: flex-end; gap: 24px; }}
.signatory {{ display: flex; flex-direction: column; align-items: center; width: 190px;
  text-align: center; }}
/* Every signature fills the same box: small uploads are scaled up, large
   ones down. Blank margins are trimmed before the image reaches this page. */
.sig-image {{ display: block; width: 170px; height: 54px; object-fit: contain;
  object-position: center bottom; }}
.sig-rule {{ display: block; width: 100%; border-top: 1px solid; margin: 4px 0 6px; }}
.sig-name {{ font-size: 14.5px; font-weight: 700; color: {INK}; }}
.sig-title {{ font: 11.5px/1.35 {SANS}; color: {MUTED}; }}
"""


def _classic(facts: CertificateFacts, url: str, images: dict[str, str]) -> str:
    ydf, yvia = logo_data("ydf")[0], logo_data("yvia")[0]
    across, down, corner, watermark = classic_ornament()
    m, band = MARGIN, 20
    name_size = _fit(facts.recipient_name, 46, 26, 26)
    subject_size = _fit(facts.subject, 24, 17, 56)
    details = detail_line(facts)
    css = f"""
.page {{ font-family: {SERIF}; }}
.paper {{ position: absolute; inset: {m}px; background: {PAPER}; border: 2px solid {RUST}; }}
.paper::after {{ content: ''; position: absolute; inset: {band + 6}px; border: 1px solid {GOLD}; }}
.band-x {{ position: absolute; left: {band + 20}px; }}
.band-y {{ position: absolute; top: {band + 20}px; width: {band}px; height: {794 - 2 * m - 2 * band - 40}px; }}
.band-y svg {{ transform-origin: 0 0; transform: rotate(90deg) translateY(-{band}px); }}
.corner {{ position: absolute; width: 76px; height: 76px; }}
.watermark {{ position: absolute; left: 50%; top: 52%; transform: translate(-50%, -50%); }}
.content {{ position: absolute; inset: 70px 100px 150px; display: flex; flex-direction: column;
  align-items: center; justify-content: center; text-align: center; gap: 10px; }}
.logos {{ display: flex; align-items: center; gap: 18px; }}
.logos i {{ width: 1px; height: 64px; background: {GOLD}; }}
.issuer {{ font: 500 15px/1.4 {SANS}; color: {RUST}; }}
.title {{ font: 700 42px/1.1 {SERIF}; margin-top: 2px; }}
.flourish {{ display: flex; align-items: center; gap: 10px; color: {SAFFRON}; font-size: 14px; }}
.flourish i {{ width: 70px; height: 1px; background: {SAFFRON}; }}
.intro {{ font: italic 18px {SERIF}; color: {MUTED}; }}
.name {{ font-family: {SERIF}; font-size: {name_size}px; color: {RUST}; padding: 0 40px 6px;
  border-bottom: 1px solid {GOLD}; }}
.statement {{ font: 18px/1.45 {SERIF}; color: {BODY}; max-width: 720px; }}
.subject {{ font: 600 {subject_size}px {SERIF}; max-width: 780px; }}
.details {{ font: 14px/1.4 {SANS}; color: {MUTED}; }}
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
        f"{_signatories(facts, images, SERIF, GOLD)}</div>",
    )


def _modern(facts: CertificateFacts, url: str, images: dict[str, str]) -> str:
    ydf, yvia = logo_data("ydf")[0], logo_data("yvia")[0]
    m = MARGIN
    name_size = _fit(facts.recipient_name, 50, 28, 22)
    subject_size = _fit(facts.subject, 24, 17, 50)
    chips = "".join(f"<span>{_escape(part)}</span>" for part in detail_parts(facts))
    css = f"""
.page {{ font-family: {SANS}; }}
.panel {{ position: absolute; left: {m}px; top: {m}px; bottom: {m}px; width: 270px;
  border-radius: 14px; overflow: hidden; background: {RUST}; }}
.panel .facets {{ position: absolute; inset: 0; opacity: .9; }}
.panel .shade {{ position: absolute; inset: 0; background: linear-gradient(180deg,
  rgba(142,48,20,.15), rgba(142,48,20,.55) 70%, rgba(142,48,20,.85)); }}
.panel .stack {{ position: absolute; inset: 0; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 22px; }}
.disc {{ width: 132px; height: 132px; border-radius: 50%; background: #fff; display: flex;
  align-items: center; justify-content: center; box-shadow: 0 0 0 5px rgba(255,255,255,.35); }}
.disc .ydf {{ height: 94px; }}
.disc .yvia {{ height: 112px; }}
.motto {{ margin-top: 10px; font: 700 15px/1.55 {SANS}; color: #fff; text-align: center; }}
.dots {{ position: absolute; right: 44px; top: 40px; }}
.accent {{ position: absolute; right: {m}px; bottom: {m}px; width: 220px; height: 10px;
  border-radius: 5px 0 0 5px; background: linear-gradient(90deg, {GOLD}, {SAFFRON}); }}
.content {{ position: absolute; left: 350px; right: 70px; top: 60px; bottom: 190px;
  display: flex; flex-direction: column; justify-content: center; gap: 12px; }}
.issuer {{ font: 600 15px/1.4 {SANS}; color: {SAFFRON}; }}
.title {{ font: 800 42px/1.08 {SANS}; letter-spacing: -.01em; }}
.bar {{ width: 64px; height: 5px; border-radius: 3px; background: {SAFFRON}; margin: 4px 0 8px; }}
.intro {{ font: italic 19px {SERIF}; color: {MUTED}; }}
.name {{ font-family: {SERIF}; font-size: {name_size}px; }}
.statement {{ font: 18px/1.45 {SANS}; color: {BODY}; max-width: 640px; }}
.subject {{ font: 700 {subject_size}px {SANS}; color: {RUST}; max-width: 660px; }}
.details {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }}
.details span {{ font: 600 12.5px/1 {SANS}; padding: 7px 12px; border-radius: 999px;
  background: {TINT}; color: {RUST}; }}
.footer {{ left: 350px; right: 70px; bottom: 62px; }}
.signatory {{ width: 175px; }}
.sig-image {{ width: 160px; }}
"""
    return _document(
        facts,
        css,
        f'<aside class="panel"><div class="facets">{facets()}</div><div class="shade"></div>'
        '<div class="stack">'
        f'<div class="disc"><img class="ydf" src="{ydf}" alt="YDF emblem"></div>'
        f'<div class="disc"><img class="yvia" src="{yvia}" alt="Young Volunteers In Action logo"></div>'
        '<p class="motto">Be the change.<br>Lead with purpose.<br>Serve with heart.</p>'
        "</div></aside>"
        f'<div class="dots">{dots()}</div>'
        '<main class="content">'
        f'<p class="issuer">{_escape(facts.issuer)}</p>'
        f'<p class="title">{_escape(facts.title)}</p><div class="bar"></div>'
        + _body_text(facts, f'<div class="details">{chips}</div>' if chips else "")
        + "</main>"
        f'<div class="footer">{_verification(facts, url)}'
        f"{_signatories(facts, images, SERIF, SAFFRON)}</div>"
        '<div class="accent"></div>',
    )


def _fretwork(facts: CertificateFacts, url: str, images: dict[str, str]) -> str:
    ydf, yvia = logo_data("ydf")[0], logo_data("yvia")[0]
    name_size = _fit(facts.recipient_name, 48, 26, 26)
    subject_size = _fit(facts.subject, 24, 17, 56)
    details = detail_line(facts)
    year = local(facts.issued_at, facts.timezone_name).year
    corner = fret_corner()
    inset = 30
    css = f"""
.page {{ font-family: {SERIF}; }}
.fret {{ position: absolute; }}
.head {{ position: absolute; left: 150px; right: 150px; top: 94px; display: grid;
  grid-template-columns: 120px 1fr 120px; align-items: center; }}
.head .ydf {{ justify-self: start; height: 92px; }}
.head .yvia {{ justify-self: end; height: 116px; }}
.head .middle {{ text-align: center; }}
.issuer {{ font: 500 15px/1.4 {SANS}; color: {MUTED}; }}
.title {{ font: 700 40px/1.1 {SERIF}; margin-top: 8px; }}
.title-mark {{ display: flex; justify-content: center; gap: 6px; margin-top: 12px; }}
.title-mark i {{ width: 9px; height: 9px; transform: rotate(45deg); background: {SAFFRON}; }}
.title-mark i:nth-child(2) {{ background: {GOLD}; }}
.content {{ position: absolute; left: 150px; right: 150px; top: 220px; bottom: 236px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; gap: 10px; }}
.intro {{ font: italic 18px {SERIF}; color: {MUTED}; }}
.name {{ font-family: {SERIF}; font-size: {name_size}px; }}
.statement {{ font: 18px/1.45 {SERIF}; color: {BODY}; max-width: 720px; }}
.subject {{ font: 700 {subject_size}px {SERIF}; color: {RUST}; max-width: 780px; }}
.details {{ font: 14px/1.4 {SANS}; color: {MUTED}; }}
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
        f'<div class="seal">{seal(year)}</div>'
        f"{_signatories(facts, images, SERIF, GOLD)}</div>",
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
