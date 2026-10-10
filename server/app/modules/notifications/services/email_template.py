"""Minimal responsive email layout; all dynamic plain-text fields are escaped."""

from html import escape


def email_html(
    title: str,
    text: str,
    *,
    action_url: str | None = None,
    action_label: str = "Open VMIS",
) -> str:
    action = (
        f'<p style="margin:24px 0"><a href="{escape(action_url, quote=True)}" style="display:inline-block;background:#c43e00;color:#ffffff;text-decoration:none;padding:12px 20px;border-radius:6px;font-weight:600">{escape(action_label)}</a></p>'
        if action_url
        else ""
    )
    return f"""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"></head>
<body style="margin:0;background:#f6f6f6;font-family:Arial,Helvetica,sans-serif;color:#202020">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0"><tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;background:#ffffff;border:1px solid #e7e7e7;border-radius:8px">
<tr><td style="padding:24px 28px;border-bottom:1px solid #eeeeee"><strong style="font-size:20px;letter-spacing:1px">VMIS</strong><br><span style="font-size:12px;color:#777777">Bhutan Youth Development Fund</span></td></tr>
<tr><td style="padding:28px"><h1 style="font-size:21px;line-height:1.4;margin:0 0 20px">{escape(title)}</h1><div style="white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;font-size:14px;line-height:1.7">{escape(text)}</div>{action}</td></tr>
<tr><td style="padding:20px 28px;border-top:1px solid #eeeeee;font-size:12px;line-height:1.6;color:#777777">This is an automated VMIS message. Please sign in to view protected details.</td></tr></table></td></tr></table></body></html>"""
