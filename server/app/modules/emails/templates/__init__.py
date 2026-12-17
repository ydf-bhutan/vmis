"""Shared VMIS email copy and presentation; transport remains in EmailService."""

from app.modules.emails.templates.content import (
    EmailTemplate,
    account_action_email,
    event_facts,
    notification_email,
    verification_email,
    with_notification_copy,
    workflow_email,
)
from app.modules.emails.templates.layout import inline_images, render_html, render_text

__all__ = [
    "EmailTemplate",
    "account_action_email",
    "event_facts",
    "inline_images",
    "notification_email",
    "render_html",
    "render_text",
    "verification_email",
    "with_notification_copy",
    "workflow_email",
]
