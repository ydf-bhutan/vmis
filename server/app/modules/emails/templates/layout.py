"""One table-based email shell; no scripts, remote assets or raw caller HTML."""

from html import escape
from urllib.parse import urlsplit

from app.modules.emails.templates.content import EmailTemplate

BRAND = "Bhutan Youth Development Fund"
FOOTER = "Sent automatically by VMIS · Bhutan Youth Development Fund."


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


def render_text(template: EmailTemplate) -> str:
    chunks = [
        "VMIS",
        BRAND,
        "",
        template.title,
        "",
        *[text + "\n" for text in template.paragraphs],
    ]
    if template.code:
        chunks.extend(["Verification code:", template.code, ""])
    action = safe_action_url(template.action_url)
    if action:
        chunks.extend([f"{template.action_label}:", action, ""])
    if template.code_hint:
        chunks.extend([template.code_hint, ""])
    if template.reference:
        chunks.extend([f"Reference: {template.reference}", ""])
    chunks.extend([template.note, "", FOOTER])
    return "\n".join(chunks)


def render_html(template: EmailTemplate) -> str:
    def text(value: str) -> str:
        return escape(value).replace("\n", "<br>")

    paragraphs = "".join(
        f'<p style="margin:0 0 16px;font-size:15px;line-height:1.65;color:#3f3f46;overflow-wrap:anywhere;word-break:break-word">{text(value)}</p>'
        for value in template.paragraphs
    )
    code = ""
    if template.code:
        code = f"""<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:24px 0"><tr><td align="center" style="background:#fff7ed;border:1px solid #fed7aa;border-radius:8px;padding:20px 12px">
<p style="margin:0 0 10px;font-size:11px;line-height:1.5;font-weight:700;letter-spacing:1px;color:#6b4b36">VERIFICATION CODE</p>
<p style="margin:0;font-family:Consolas,Menlo,monospace;font-size:32px;font-weight:700;line-height:1.25;letter-spacing:6px;color:#18181b"><span dir="ltr" style="white-space:nowrap">{escape(template.code)}</span></p>
</td></tr></table>"""
    action = ""
    url = safe_action_url(template.action_url)
    if url:
        escaped_url = escape(url, quote=True)
        action = f'''<table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px 0"><tr><td bgcolor="#c43e00" style="border-radius:6px;mso-padding-alt:12px 20px"><a href="{escaped_url}" style="display:inline-block;padding:12px 20px;border:1px solid #c43e00;border-radius:6px;background:#c43e00;color:#ffffff;font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:20px;font-weight:700;text-decoration:none">{escape(template.action_label)}</a></td></tr></table>'''
        if template.link_fallback:
            action += f'<p style="margin:0 0 20px;font-size:12px;line-height:1.6;color:#71717a">If the button does not work, copy and paste this link into your browser:<br><a href="{escaped_url}" style="color:#9a3412;overflow-wrap:anywhere;word-break:break-all">{escaped_url}</a></p>'
    hint = (
        f'<p style="margin:0 0 20px;font-size:13px;line-height:1.6;color:#52525b">{text(template.code_hint)}</p>'
        if template.code_hint
        else ""
    )
    reference = (
        f'<p style="margin:0 0 20px;font-size:12px;line-height:1.6;color:#71717a;overflow-wrap:anywhere;word-break:break-word">Reference: {text(template.reference)}</p>'
        if template.reference
        else ""
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="format-detection" content="telephone=no,date=no,address=no,email=no"><title>{escape(template.subject)}</title>
<style>@media only screen and (max-width:480px){{.email-outer{{padding:16px 8px!important}}.email-content{{padding:24px 20px!important}}.email-header{{padding:24px 20px 0!important}}}}</style></head>
<body style="margin:0;padding:0;background:#f5f5f4;color:#18181b;font-family:Arial,Helvetica,sans-serif;-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%">
<div aria-hidden="true" style="display:none;max-height:0;max-width:0;overflow:hidden;opacity:0;font-size:1px;line-height:1px;mso-hide:all">{escape(template.preheader[:180])}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width:100%;background:#f5f5f4"><tr><td class="email-outer" align="center" style="padding:32px 16px">
<!--[if mso]><table role="presentation" width="560" cellpadding="0" cellspacing="0"><tr><td><![endif]-->
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:560px;background:#ffffff;border:1px solid #e7e5e4;border-radius:10px">
<tr><td class="email-header" style="padding:28px 32px 0"><p style="margin:0;font-size:19px;line-height:1.4;font-weight:700;letter-spacing:0.5px;color:#18181b">VMIS</p><p style="margin:4px 0 0;font-size:12px;line-height:1.5;color:#71717a">{BRAND}</p></td></tr>
<tr><td class="email-content" style="padding:28px 32px"><h1 style="margin:0 0 20px;font-size:24px;line-height:1.3;font-weight:700;color:#18181b;overflow-wrap:anywhere;word-break:break-word">{escape(template.title)}</h1>
{paragraphs}{code}{action}{hint}{reference}<p style="margin:0;font-size:13px;line-height:1.65;color:#71717a;overflow-wrap:anywhere;word-break:break-word">{text(template.note)}</p></td></tr></table>
<!--[if mso]></td></tr></table><![endif]-->
<p style="margin:16px 0 0;font-size:11px;line-height:1.6;color:#78716c;text-align:center">{FOOTER}</p>
</td></tr></table></body></html>"""
