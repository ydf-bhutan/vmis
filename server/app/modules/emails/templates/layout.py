"""One table-based email shell; no scripts, remote assets or raw caller HTML."""

from datetime import UTC, datetime
from functools import cache
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from app.modules.emails.templates.formatting import EmailTemplate

BRAND = "Bhutan Youth Development Fund"
PROGRAMME = "Young Volunteers In Action"
SIGN_OFF = f"{PROGRAMME} team"
CONTACT_EMAIL = "info@bhutanyouth.org"
CONTACT_PHONE = "+975 2 327483"
ADDRESS = "Post Box 255, Thimphu, Bhutan"
WEBSITE = "https://www.bhutanyouth.org/"
SOCIAL_LINKS = (
    ("Facebook", "facebook", "https://www.facebook.com/BHUTAN.YDF/"),
    ("Instagram", "instagram", "https://www.instagram.com/ydfse_bhutan/"),
    (
        "YouTube",
        "youtube",
        "https://www.youtube.com/channel/UC7qPjm1A_2u70uBUYoKsAdg",
    ),
)
TAGLINE = ("Be the change.", "Lead with purpose.", "Serve with heart.")
HELP = f"Need help? Email {CONTACT_EMAIL} or call {CONTACT_PHONE}."
ASSETS = Path(__file__).with_name("assets")

FONT = "font-family:Arial,Helvetica,sans-serif"
WRAP = "overflow-wrap:anywhere;word-break:break-word"
TABLE = 'role="presentation" cellpadding="0" cellspacing="0" border="0"'
INK, BODY, MUTED = "#29231d", "#50473d", "#6b5f52"
LINK, BUTTON, CREAM, LINE = "#b54708", "#c2410c", "#fff7ec", "#eadbc9"


@cache
def inline_images() -> dict[str, bytes]:
    """PNG files attached to each message and referenced as `cid:<name>@vmis`.

    Embedding keeps the logo visible without fetching anything remote.
    """
    return {
        name: (ASSETS / f"{name}.png").read_bytes()
        for name in ("logo", *(key for _, key, _ in SOCIAL_LINKS))
    }


def safe_action_url(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"https", "http"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or "\\" in value
            or any(ord(c) <= 32 or ord(c) == 127 for c in value)
        ):
            return None
        _ = parsed.port
    except ValueError:
        return None
    return value


def _footer_note() -> str:
    year = datetime.now(UTC).year
    return f"© {year} {BRAND}. This is an automated message from VMIS."


def _legal_links(site_url: str | None) -> list[tuple[str, str]]:
    root = safe_action_url(site_url)
    if not root:
        return []
    root = root.rstrip("/")
    return [
        ("Privacy policy", f"{root}/privacy"),
        ("Terms of service", f"{root}/terms"),
    ]


def render_text(template: EmailTemplate, site_url: str | None = None) -> str:
    chunks = [PROGRAMME, BRAND, "", template.title, "", template.greeting, ""]
    chunks.extend(text + "\n" for text in template.paragraphs)
    if template.facts:
        chunks.extend([*(f"{name}: {value}" for name, value in template.facts), ""])
    for label, url in template.items:
        if safe_action_url(url):
            chunks.extend([f"{label}:", url, ""])
    if template.code:
        chunks.extend(["Verification code:", template.code, ""])
    action = safe_action_url(template.action_url)
    if action:
        chunks.extend([f"{template.action_label}:", action, ""])
    if template.code_hint:
        chunks.extend([template.code_hint, ""])
    if template.steps:
        chunks.append(template.steps_title)
        chunks.extend(f"{i}. {step}" for i, step in enumerate(template.steps, 1))
        chunks.append("")
    chunks.extend(["Warm regards,", SIGN_OFF, "", template.note, "", HELP, "", "--"])
    chunks.extend(
        [
            BRAND,
            ADDRESS,
            f"Website: {WEBSITE}",
            *(f"{label}: {url}" for label, _, url in SOCIAL_LINKS),
            *(f"{label}: {url}" for label, url in _legal_links(site_url)),
            "",
            _footer_note(),
        ]
    )
    return "\n".join(chunks)


def _text(value: str) -> str:
    return escape(value).replace("\n", "<br>")


def _paragraph(html: str, size: int = 16, color: str = BODY, gap: int = 16) -> str:
    height = {16: 26, 14: 22}[size]
    return f'<p style="margin:0 0 {gap}px;{FONT};font-size:{size}px;line-height:{height}px;color:{color};{WRAP}">{html}</p>'


def _panel(content: str, align: str = "left", inset: int = 22) -> str:
    return f'<table {TABLE} width="100%" style="margin:8px 0 24px"><tr><td align="{align}" bgcolor="{CREAM}" style="background:{CREAM};border-radius:8px;padding:16px {inset}px">{content}</td></tr></table>'


def _facts(template: EmailTemplate) -> str:
    rows = "".join(
        f'<tr><td valign="top" width="60" style="padding:5px 16px 5px 0;{FONT};font-size:14px;line-height:22px;color:{MUTED}">{_text(name)}</td>'
        f'<td valign="top" style="padding:5px 0;{FONT};font-size:15px;line-height:22px;font-weight:700;color:{INK};{WRAP}">{_text(value)}</td></tr>'
        for name, value in template.facts
    )
    return _panel(f"<table {TABLE}>{rows}</table>")


def _items(template: EmailTemplate) -> str:
    """Links to several records; any lines after the first are plain details."""
    rows = []
    for label, url in template.items:
        if not safe_action_url(url):
            continue
        name, _, details = label.partition("\n")
        more = (
            f'<br><span style="font-size:14px;font-weight:400;color:{BODY}">{_text(details)}</span>'
            if details
            else ""
        )
        rows.append(
            f'<p style="margin:0;padding:6px 0;{FONT};font-size:16px;line-height:24px;font-weight:700;{WRAP}"><a href="{escape(url, quote=True)}" style="color:{LINK}">{escape(name)}</a>{more}</p>'
        )
    return _panel("".join(rows))


def _code(code: str) -> str:
    return _panel(
        f'<p style="margin:6px 0 8px;{FONT};font-size:14px;line-height:20px;color:{MUTED}">Your verification code</p>'
        f'<p style="margin:0 0 6px;font-family:Consolas,Menlo,monospace;font-size:36px;line-height:44px;font-weight:700;letter-spacing:6px;color:{INK}"><span dir="ltr" style="white-space:nowrap">{escape(code)}</span></p>',
        "center",
        inset=8,
    )


def _steps(template: EmailTemplate) -> str:
    rows = "".join(
        f'<tr><td valign="top" width="26" style="padding:0 0 10px;{FONT};font-size:15px;line-height:24px;font-weight:700;color:{LINK}">{i}.</td>'
        f'<td valign="top" style="padding:0 0 10px;{FONT};font-size:15px;line-height:24px;color:{BODY}">{_text(step)}</td></tr>'
        for i, step in enumerate(template.steps, 1)
    )
    return f'<h2 style="margin:8px 0 12px;{FONT};font-size:17px;line-height:24px;font-weight:700;color:{INK}">{escape(template.steps_title)}</h2><table {TABLE} style="margin:0 0 14px">{rows}</table>'


def _content(template: EmailTemplate) -> str:
    parts = [_paragraph(_text(template.greeting))]
    parts.extend(_paragraph(_text(value)) for value in template.paragraphs)
    if template.facts:
        parts.append(_facts(template))
    if template.items:
        parts.append(_items(template))
    if template.code:
        parts.append(_code(template.code))
    fallback = ""
    url = safe_action_url(template.action_url)
    if url:
        href = escape(url, quote=True)
        parts.append(
            f'<table {TABLE} style="margin:8px 0 24px"><tr><td bgcolor="{BUTTON}" style="background:{BUTTON};border-radius:8px;mso-padding-alt:14px 28px"><a href="{href}" style="display:inline-block;padding:14px 28px;{FONT};font-size:16px;line-height:20px;font-weight:700;color:#ffffff;text-decoration:none">{escape(template.action_label)}</a></td></tr></table>'
        )
        if template.link_fallback:
            fallback = f'<p style="margin:14px 0 0;{FONT};font-size:13px;line-height:21px;color:{MUTED}">If the button does not work, copy and paste this link into your browser:<br><a href="{href}" style="color:{LINK};overflow-wrap:anywhere;word-break:break-all">{href}</a></p>'
    if template.code_hint:
        parts.append(_paragraph(_text(template.code_hint), 14, INK, 24))
    if template.steps:
        parts.append(_steps(template))
    parts.append(
        _paragraph(
            f'Warm regards,<br><strong style="color:{INK}">{SIGN_OFF}</strong>', gap=24
        )
    )
    help_text = escape(HELP).replace(
        CONTACT_EMAIL,
        f'<a href="mailto:{CONTACT_EMAIL}" style="color:{LINK}">{CONTACT_EMAIL}</a>',
    )
    parts.append(
        f'<p style="margin:0;padding-top:20px;border-top:1px solid {LINE};{FONT};font-size:13px;line-height:21px;color:{MUTED};{WRAP}">{_text(template.note)} {help_text}</p>{fallback}'
    )
    return "".join(parts)


def _columns(*columns: tuple[int, str, str]) -> str:
    """Columns that wrap on narrow screens even where media queries are removed.

    Outlook for Windows ignores inline-block, so it gets real table cells.
    """
    cells = "<!--[if mso]></td><![endif]-->".join(
        f'<!--[if mso]><td width="{width}" valign="top"><![endif]--><div style="display:inline-block;vertical-align:top;width:100%;max-width:{width}px"><div style="padding:0 12px 24px 0;{style}">{content}</div></div>'
        for width, style, content in columns
    )
    return f'<div style="font-size:0;line-height:0"><!--[if mso]><table {TABLE}><tr><![endif]-->{cells}<!--[if mso]></td></tr></table><![endif]--></div>'


def _footer(site_url: str | None) -> str:
    heading = f"margin:0 0 8px;{FONT};font-size:13px;line-height:20px;font-weight:700;color:{INK}"
    cell = f"{FONT};font-size:14px;line-height:24px;color:{BODY}"

    def link(label: str, url: str) -> str:
        return f'<a href="{escape(url, quote=True)}" style="color:{BODY};text-decoration:underline">{escape(label)}</a>'

    social = "".join(
        f'<td style="padding:0 10px 0 0"><a href="{url}" style="text-decoration:none"><img src="cid:{key}@vmis" width="36" height="36" alt="{label}" style="display:block;border:0;{FONT};font-size:12px;color:{BODY}"></a></td>'
        for label, key, url in SOCIAL_LINKS
    )
    links = "<br>".join(
        link(label, url)
        for label, url in [("bhutanyouth.org", WEBSITE), *_legal_links(site_url)]
    )
    email = link(CONTACT_EMAIL, f"mailto:{CONTACT_EMAIL}")
    phone = link(CONTACT_PHONE, "tel:" + CONTACT_PHONE.replace(" ", ""))
    tagline = "<br>".join(TAGLINE)
    follow = (
        f'<p style="{heading}">Follow YDF</p><table {TABLE}><tr>{social}</tr></table>'
    )
    top = _columns(
        (
            414,
            f"font-family:Georgia,'Times New Roman',serif;font-size:22px;line-height:30px;color:{INK}",
            tagline,
        ),
        (164, cell, follow),
    )
    details = _columns(
        (226, cell, f'<p style="{heading}">Address</p>{BRAND}<br>{ADDRESS}'),
        (188, cell, f'<p style="{heading}">Contact</p>{email}<br>{phone}'),
        (164, cell, f'<p style="{heading}">Links</p>{links}'),
    )
    return f"""{top}
<table {TABLE} width="100%" style="margin:4px 0 0"><tr><td style="border-top:1px solid {LINE};font-size:0;line-height:0;height:28px">&nbsp;</td></tr></table>
{details}
<p style="margin:4px 0 0;{FONT};font-size:12px;line-height:20px;color:{MUTED}">{_footer_note()}</p>"""


def render_html(template: EmailTemplate, site_url: str | None = None) -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"><meta name="format-detection" content="telephone=no,date=no,address=no,email=no"><title>{escape(template.subject)}</title>
<style>@media only screen and (max-width:560px){{.outer{{padding:0!important}}.card{{border-radius:0!important;border-left:0!important;border-right:0!important}}.pad{{padding-left:22px!important;padding-right:22px!important}}}}</style></head>
<body style="margin:0;padding:0;background:#f6f1ea;color:{INK};{FONT};-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%">
<div aria-hidden="true" style="display:none;max-height:0;max-width:0;overflow:hidden;opacity:0;font-size:1px;line-height:1px;mso-hide:all">{escape(template.preheader[:180])}</div>
<table {TABLE} width="100%" bgcolor="#f6f1ea" style="width:100%;background:#f6f1ea"><tr><td class="outer" align="center" style="padding:36px 16px">
<!--[if mso]><table role="presentation" width="680" cellpadding="0" cellspacing="0"><tr><td><![endif]-->
<table {TABLE} class="card" width="100%" bgcolor="#ffffff" style="width:100%;max-width:680px;background:#ffffff;border:1px solid {LINE};border-radius:12px;border-collapse:separate;overflow:hidden">
<tr><td class="pad" style="padding:24px 48px;border-bottom:1px solid {LINE}"><table {TABLE}><tr><td width="64" style="padding-right:14px"><img src="cid:logo@vmis" width="64" height="64" alt="YDF" style="display:block;border:0;{FONT};font-size:14px;color:{INK}"></td><td style="{FONT}"><p style="margin:0;font-size:18px;line-height:24px;font-weight:700;color:{INK}">{PROGRAMME}</p><p style="margin:2px 0 0;font-size:13px;line-height:20px;color:{MUTED}">{BRAND}</p></td></tr></table></td></tr>
<tr><td class="pad" style="padding:40px 48px"><h1 style="margin:0 0 20px;{FONT};font-size:28px;line-height:36px;font-weight:700;color:{INK};{WRAP}">{escape(template.title)}</h1>{_content(template)}</td></tr>
<tr><td class="pad" bgcolor="{CREAM}" style="background:{CREAM};border-top:1px solid {LINE};padding:36px 48px 28px">{_footer(site_url)}</td></tr></table>
<!--[if mso]></td></tr></table><![endif]-->
</td></tr></table></body></html>"""
