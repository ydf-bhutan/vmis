from __future__ import annotations

import base64
import html
import re
from datetime import datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import qrcode

from app.modules.events.schemas.event import EventCertificateRead

_LOGO_PATH = Path(__file__).resolve().parents[1] / "vmis-logo.png"
_FONT_FAMILY = {
    "SANS": "Arial, sans-serif",
    "CLASSIC": "Georgia, serif",
    "SERIF": "'Times New Roman', serif",
}


def _escape(value: str | None) -> str:
    return html.escape(value or "", quote=True)


def _image_data(value: str | None) -> str:
    if not value:
        return ""
    if value.startswith("data:image/"):
        return value
    encoded = base64.b64encode(value.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def _replace_cid_placeholders(value: str, cid: str | None) -> str:
    if cid:
        return (
            value.replace("{{volunteer_cid}}", cid)
            .replace("{{cid}}", cid)
            .replace("volunteer_cid", cid)
        )

    # Templates commonly include a CID label next to the placeholder. Replace
    # that whole phrase so the fallback does not render as "CID CID unavailable".
    value = re.sub(
        r"\bCID\s+(?:No\.?\s+)?(?:\{\{(?:cid|volunteer_cid)\}\}|volunteer_cid)(?:\s+No\.?)?",
        "CID unavailable",
        value,
        flags=re.IGNORECASE,
    )
    return (
        value.replace("{{volunteer_cid}}", "CID unavailable")
        .replace("{{cid}}", "CID unavailable")
        .replace("volunteer_cid", "CID unavailable")
    )


def _event_date(value: datetime | None, timezone_name: str) -> str:
    if value is None:
        return ""
    local = value.astimezone(ZoneInfo(timezone_name))
    return f"{local.strftime('%b')} {local.day}, {local.year}, {local.strftime('%I:%M %p').lstrip('0')} GMT{local.strftime('%z')[:3]}:{local.strftime('%z')[3:]}"


def _masked_cid(value: str | None) -> str:
    if value and "*" in value:
        return value
    digits = "".join(character for character in (value or "") if character.isdigit())
    if len(digits) < 7:
        return "CID unavailable"
    return f"{digits[:3]}{'*' * (len(digits) - 7)}{digits[-4:]}"


def _verification_qr(value: str | None) -> str:
    if not value:
        return ""
    qr = qrcode.make(value)
    output = BytesIO()
    qr.save(output, format="PNG")
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode(
        "ascii"
    )


def _render_html_template(certificate: EventCertificateRead, template_html: str) -> str:
    qr_data = _verification_qr(certificate.verification_url)
    values = {
        "participant_name": certificate.volunteer_name,
        "volunteer_cid": _masked_cid(certificate.volunteer_cid),
        "volunteer_hours": f"{Decimal(certificate.volunteer_hours):.2f}",
        "event_name": certificate.event_title,
        "event_date": _event_date(
            certificate.event_start_at, certificate.timezone_name
        ),
        "event_type": certificate.event_type_name,
        "certificate_number": certificate.certificate_number,
        "organization_name": certificate.organization_name or "",
        "signer_name": certificate.signature_blocks[0].get("name", "")
        if certificate.signature_blocks
        else "",
        "signer_title": certificate.signature_blocks[0].get("title", "")
        if certificate.signature_blocks
        else "",
        "issue_date": _event_date(certificate.issued_at, certificate.timezone_name),
        "verification_url": certificate.verification_url or "",
        "verification_qr_data": qr_data,
    }
    rendered = re.sub(
        r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}",
        lambda match: _escape(values.get(match.group(1), "")),
        template_html,
    )
    if qr_data and not re.search(r"\{\{\s*verification_qr_data\s*\}\}", template_html):
        verification = (
            '<div style="position:fixed;right:20px;bottom:16px;z-index:999;'
            "display:flex;flex-direction:column;align-items:center;gap:4px;"
            "padding:8px;background:#fff;border:1px solid #ddd;border-radius:8px;"
            'font:12px Arial,sans-serif;color:#29231f">'
            f'<img src="{qr_data}" alt="Certificate verification QR code" '
            'style="width:88px;height:88px;object-fit:contain">'
            "<span>Verify certificate</span></div>"
        )
        closing_tag = re.search(r"</body\s*>|</html\s*>", rendered, re.IGNORECASE)
        if closing_tag:
            rendered = (
                rendered[: closing_tag.start()]
                + verification
                + rendered[closing_tag.start() :]
            )
        else:
            rendered += verification
    return rendered


def render_certificate_html(
    certificate: EventCertificateRead,
    layout_assets: dict[str, str] | None = None,
    *,
    template_html: str | None = None,
) -> str:
    if template_html:
        return _render_html_template(certificate, template_html)
    if certificate.background_svg and certificate.background_svg.startswith(
        ("data:image/png;base64,", "data:image/jpeg;base64,")
    ):
        artwork = _image_data(certificate.background_svg)
        return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page {{ size:A4 {"landscape" if certificate.orientation == "LANDSCAPE" else "portrait"};margin:0; }}
* {{ box-sizing:border-box; }} html,body {{ width:100%;height:100%;margin:0; }}
.certificate {{ container-type:inline-size;position:relative;width:100%;height:100%;overflow:hidden;background:#fff url('{artwork}') center/100% 100% no-repeat;print-color-adjust:exact;-webkit-print-color-adjust:exact; }}
.participant {{ position:absolute;left:18%;top:55%;width:64%;height:11%;display:flex;align-items:center;justify-content:center;overflow:hidden;text-align:center;overflow-wrap:anywhere;font:italic 4.2cqw Georgia,serif;color:{_escape(certificate.text_color)}; }}
@media print {{ html,body {{ width:{"297mm" if certificate.orientation == "LANDSCAPE" else "210mm"};height:{"210mm" if certificate.orientation == "LANDSCAPE" else "297mm"}; }} .certificate {{ width:{"297mm" if certificate.orientation == "LANDSCAPE" else "210mm"};height:{"210mm" if certificate.orientation == "LANDSCAPE" else "297mm"}; }} }}
</style></head><body><main class="certificate"><div class="participant">{_escape(certificate.volunteer_name)}</div></main></body></html>"""
    qr_data = _verification_qr(certificate.verification_url)
    landscape = certificate.orientation == "LANDSCAPE"
    ratio = "297 / 210" if landscape else "210 / 297"
    logo = base64.b64encode(_LOGO_PATH.read_bytes()).decode("ascii")
    organization = (
        f'<img class="organization-logo" src="{_escape(certificate.organization_logo_data)}" alt="Organization logo">'
        if certificate.organization_logo_data
        else f'<span class="organization-name">{_escape(certificate.organization_name)}</span>'
        if certificate.organization_name and certificate.organization_name.strip()
        else ""
    )
    cid = _masked_cid(certificate.volunteer_cid)
    participation = _replace_cid_placeholders(certificate.participation_text, cid)
    event_details = " · ".join(
        value
        for value in (
            certificate.event_type_name if certificate.show_event_type else "",
            _event_date(certificate.event_start_at, certificate.timezone_name)
            if certificate.show_event_date
            else "",
        )
        if value
    )
    event_line = (
        f'<p class="event-meta">{_escape(event_details)}</p>' if event_details else ""
    )
    number = (
        f'<p class="certificate-number">Certificate no. {_escape(certificate.certificate_number)}</p>'
        if certificate.show_certificate_number
        else ""
    )
    signers = "".join(
        '<div class="signer">'
        f'<img src="{_escape(signer.get("image_data", ""))}" alt="{_escape(signer.get("name", ""))} signature">'
        '<span class="signer-rule" aria-hidden="true"></span>'
        f'<span class="signer-name">{_escape(signer.get("name", ""))}</span>'
        f"<span>{_escape(signer.get('title', ''))}</span>"
        "</div>"
        for signer in certificate.signature_blocks
    )
    background = _image_data(certificate.background_svg)
    # This HTML is embedded in an iframe as a string. Single quotes keep the
    # CSS URL inside the surrounding double-quoted style attribute intact.
    background_style = f"background-image:url('{background}');" if background else ""
    if certificate.layout_json is not None:
        return _render_visual_layout(
            certificate, layout_assets or {}, logo, background_style
        )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
@page {{ size: A4 {"landscape" if landscape else "portrait"}; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ width:100%; height:100%; margin:0; }}
body {{ display:flex; align-items:center; justify-content:center; background:#fff; }}
.certificate {{ container-type:size; position:relative; display:flex; flex-direction:column; align-items:center; justify-content:center; width:100%; height:100%; aspect-ratio:{ratio}; overflow:hidden; padding:5% 7% 15%; text-align:center; line-height:1.4; color:{_escape(certificate.text_color)}; font-family:{_FONT_FAMILY.get(certificate.font_family, _FONT_FAMILY["SERIF"])}; background-color:#fffdf9; background-size:cover; print-color-adjust:exact; -webkit-print-color-adjust:exact; }}
.logos {{ width:100%; display:flex; align-items:center; justify-content:{"space-between" if organization else "center"}; gap:4%; margin-bottom:2%; }}
.logos img {{ height:6cqw; max-width:22%; object-fit:contain; }}
.logos .organization-logo {{ margin-left:auto; }}
.organization-name {{ max-width:28%; font-size:1.6cqw; font-weight:600; }}
p, h1 {{ margin:0; overflow-wrap:anywhere; }}
.brand {{ max-width:100%; color:{_escape(certificate.accent_color)}; font-size:1.8cqw; font-weight:600; letter-spacing:.18em; }}
h1 {{ max-width:100%; margin-top:2%; font-size:4cqw; line-height:1.1; font-weight:700; }}
.intro {{ margin-top:2%; font-size:2.2cqw; }}
.volunteer {{ max-width:100%; margin-top:1%; font-size:4.2cqw; font-weight:700; }}
.participation {{ margin-top:1%; font-size:2.1cqw; }}
.event-name {{ max-width:100%; margin-top:1%; font-size:3.2cqw; font-weight:600; }}
.event-meta {{ margin-top:1%; color:{_escape(certificate.accent_color)}; font-size:1.9cqw; opacity:.8; }}
.certificate-number {{ margin-top:2%; color:{_escape(certificate.accent_color)}; font-size:1.7cqw; opacity:.8; }}
.verification {{ position:absolute; bottom:6%; left:7%; display:flex; flex-direction:column; align-items:center; gap:.4cqw; width:10cqw; font-size:1cqw; overflow-wrap:anywhere; }}
.verification img {{ width:8cqw; height:8cqw; object-fit:contain; }}
.signatures {{ position:absolute; z-index:1; right:7%; bottom:7%; left:22%; display:flex; align-items:flex-end; justify-content:center; gap:8%; width:71%; min-height:7cqw; }}
.signer {{ position:relative; z-index:1; display:flex; flex:1 1 0; min-width:0; min-height:7cqw; flex-direction:column; align-items:center; font-size:1.5cqw; }}
.signer img {{ width:auto; max-width:100%; height:4cqw; max-height:4cqw; margin-bottom:.5cqw; object-fit:contain; filter:brightness(0) saturate(100%) invert(20%) sepia(86%) saturate(2495%) hue-rotate(212deg) brightness(98%) contrast(97%); }}
.signer-rule {{ display:block; width:100%; border-top:1px solid color-mix(in srgb, currentColor 30%, transparent); margin-bottom:.5cqw; }}
.signer-name {{ max-width:100%; overflow:hidden; font-size:1.7cqw; font-weight:600; text-overflow:ellipsis; white-space:nowrap; }}
@media screen {{ .certificate {{ width:100%; height:100%; }} }}
@media print {{
  html, body {{ width:{"297mm" if landscape else "210mm"}; height:{"210mm" if landscape else "297mm"}; }}
  .certificate {{ width:{"297mm" if landscape else "210mm"}; height:{"210mm" if landscape else "297mm"}; break-inside:avoid; page-break-after:avoid; }}
}}
</style></head><body><main class="certificate" style="{background_style}">
<div class="logos"><img src="data:image/png;base64,{logo}" alt="VMIS logo">{organization}</div>
<p class="brand">{_escape(certificate.brand_label)}</p>
<h1>{_escape(certificate.certificate_title)}</h1>
<p class="intro">{_escape(certificate.intro_text)}</p>
<p class="volunteer">{_escape(certificate.volunteer_name)}</p>
<p class="participation">{_escape(participation)}</p>
<p class="event-name">{_escape(certificate.event_title)}</p>
{event_line}{number}
{f'<div class="verification"><img src="{qr_data}" alt="Certificate verification QR code"><span>Verify certificate</span></div>' if qr_data else ""}
<div class="signatures">{signers}</div>
</main></body></html>"""


def _render_visual_layout(
    certificate: EventCertificateRead,
    assets: dict[str, str],
    logo: str,
    background_style: str,
) -> str:
    layout = certificate.layout_json
    if layout is None:
        return ""
    cid = certificate.volunteer_cid.strip() if certificate.volunteer_cid else None
    qr_data = _verification_qr(certificate.verification_url)
    values = {
        "participant_name": certificate.volunteer_name,
        "volunteer_cid": cid or "CID unavailable",
        "event_name": certificate.event_title,
        "event_date": _event_date(
            certificate.event_start_at, certificate.timezone_name
        ),
        "event_type": certificate.event_type_name,
        "certificate_number": certificate.certificate_number,
        "organization_name": certificate.organization_name or "",
        "signer_name": certificate.signature_blocks[0].get("name", "")
        if certificate.signature_blocks
        else "",
        "signer_title": certificate.signature_blocks[0].get("title", "")
        if certificate.signature_blocks
        else "",
        "issue_date": _event_date(certificate.issued_at, certificate.timezone_name),
        "volunteer_hours": f"{Decimal(certificate.volunteer_hours):.2f}",
        "verification_url": certificate.verification_url or "",
        "verification_qr_data": qr_data,
    }
    font_family = {
        "SANS": "Arial, sans-serif",
        "CLASSIC": "Georgia, serif",
        "SERIF": "'Times New Roman', serif",
    }
    rendered: list[str] = []
    for element in sorted(layout.elements, key=lambda item: item.z_index):
        text = (
            values.get(element.field or "", "")
            if element.type == "dynamic_text"
            else (element.text or "")
        )
        text = _replace_cid_placeholders(text, cid)
        if (
            (element.field == "event_type" and not certificate.show_event_type)
            or (element.field == "event_date" and not certificate.show_event_date)
            or (
                element.field == "certificate_number"
                and not certificate.show_certificate_number
            )
        ):
            text = ""
        font_size = element.font_size
        if element.type == "dynamic_text" and element.field in {
            "participant_name",
            "event_name",
        }:
            # Long names should scale down to their assigned box before wrapping.
            available_width = element.width * layout.canvas_width * 0.92
            font_size = max(
                8, min(font_size, int(available_width / max(1, len(text) * 0.55)))
            )
        # Older visual layouts can contain white brand/event metadata text. These
        # fields sit on the light certificate background, so use the template's
        # configured brand color rather than a saved low-contrast text color.
        text_color = (
            certificate.accent_color
            if element.id == "brand-line"
            or element.field in {"event_type", "event_date", "certificate_number"}
            else element.color
        )
        style = (
            f"left:{element.x * 100:.4f}%;top:{element.y * 100:.4f}%;"
            f"width:{element.width * 100:.4f}%;height:{element.height * 100:.4f}%;"
            f"font-size:{font_size / layout.canvas_width * 100:.4f}cqw;"
            f"font-family:{font_family[element.font_family]};font-weight:{element.font_weight};"
            f"color:{text_color};text-align:{element.alignment};transform:rotate({element.rotation}deg)"
        )
        if element.type == "image":
            src = assets.get(str(element.file_id), "")
            if src:
                rendered.append(
                    f'<img class="layout-image" style="{style}" src="{_escape(src)}" alt="">'
                )
            continue
        rendered.append(
            f'<div class="layout-text" style="{style}">{_escape(text)}</div>'
        )
    landscape = layout.orientation == "LANDSCAPE"
    has_organization_mark = bool(
        certificate.organization_logo_data
        or (certificate.organization_name and certificate.organization_name.strip())
    )
    organization_mark = (
        f'<img class="organization-logo" src="{_escape(certificate.organization_logo_data)}" alt="Organization logo">'
        if certificate.organization_logo_data
        else f'<span class="organization-name">{_escape(certificate.organization_name)}</span>'
        if has_organization_mark
        else ""
    )
    logos = f'<div class="logos {"with-organization" if has_organization_mark else "single-logo"}"><img src="data:image/png;base64,{logo}" alt="VMIS logo">{organization_mark}</div>'
    verification = (
        f'<div class="verification"><img src="{qr_data}" alt="Certificate verification QR code"><span>Verify certificate</span></div>'
        if qr_data
        else ""
    )
    signers = "".join(
        '<div class="signer">'
        f'<img src="{_escape(signer.get("image_data", ""))}" alt="{_escape(signer.get("name", ""))} signature">'
        '<span class="signer-rule" aria-hidden="true"></span>'
        f'<span class="signer-name">{_escape(signer.get("name", ""))}</span>'
        f"<span>{_escape(signer.get('title', ''))}</span>"
        "</div>"
        for signer in certificate.signature_blocks
    )
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
@page {{ size:A4 {"landscape" if landscape else "portrait"}; margin:0; }}
* {{ box-sizing:border-box; }} html,body {{ width:100%;height:100%;margin:0; }}
body {{ display:flex;align-items:center;justify-content:center;background:#fff; }}
.certificate {{ container-type:inline-size;position:relative;width:100%;height:100%;overflow:hidden;background-color:#fffdf9;background-size:100% 100%;{background_style}print-color-adjust:exact;-webkit-print-color-adjust:exact; }}
.layout-text,.layout-image {{ position:absolute;display:flex;align-items:center;justify-content:center;overflow:hidden;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.2; }}
.layout-image {{ object-fit:contain; }}
.logos {{ position:absolute;z-index:1;top:4%;left:4%;right:4%;height:10%;display:flex;align-items:center;justify-content:space-between; }}
.logos img {{ width:12%;height:100%;object-fit:contain; }} .logos.single-logo {{ justify-content:center; }}
.organization-logo {{ margin-left:auto; }} .organization-name {{ width:28%;font-size:1.6cqw;font-weight:600;text-align:center;overflow-wrap:anywhere; }}
.verification {{ position:absolute;z-index:2;left:3%;bottom:7%;display:flex;flex-direction:column;align-items:center;gap:.4cqw;width:12%;font-size:1cqw; }}
.verification img {{ width:8cqw;height:8cqw;object-fit:contain; }}
.signatures {{ position:absolute;z-index:2;right:7%;bottom:7%;left:7%;display:flex;align-items:flex-end;justify-content:center;gap:8%;width:86%;min-height:7cqw;color:{_escape(certificate.text_color)}; }}
.signer {{ display:flex;flex:1 1 0;min-width:0;min-height:7cqw;flex-direction:column;align-items:center;font-size:1.5cqw;text-align:center; }}
.signer img {{ width:auto;max-width:100%;height:4cqw;max-height:4cqw;margin-bottom:.5cqw;object-fit:contain;filter:brightness(0) saturate(100%) invert(20%) sepia(86%) saturate(2495%) hue-rotate(212deg) brightness(98%) contrast(97%); }}
.signer-rule {{ display:block;width:100%;border-top:1px solid color-mix(in srgb,currentColor 30%,transparent);margin-bottom:.5cqw; }}
.signer-name {{ max-width:100%;overflow:hidden;font-size:1.7cqw;font-weight:600;text-overflow:ellipsis;white-space:nowrap; }}
@media print {{ html,body {{ width:{"297mm" if landscape else "210mm"};height:{"210mm" if landscape else "297mm"}; }} .certificate {{ width:{"297mm" if landscape else "210mm"};height:{"210mm" if landscape else "297mm"};break-inside:avoid;page-break-after:avoid; }} }}
</style></head><body><main class="certificate" style="{background_style}">{logos}{"".join(rendered)}{verification}<div class="signatures">{signers}</div></main></body></html>"""
