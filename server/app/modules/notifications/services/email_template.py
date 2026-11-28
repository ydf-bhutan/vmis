"""Compatibility entry point for the shared system-wide VMIS email layout."""

from app.modules.emails.templates import notification_email, render_html


def email_html(
    title: str,
    text: str,
    *,
    action_url: str | None = None,
    action_label: str = "View in VMIS",
) -> str:
    return render_html(notification_email(title, text, action_url, action_label))
