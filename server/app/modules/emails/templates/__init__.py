"""Shared VMIS email copy and presentation; transport remains in EmailService."""

from app.modules.emails.templates.content import (
    EmailTemplate,
    account_action_email,
    notification_email,
    verification_email,
    workflow_email,
)
from app.modules.emails.templates.layout import render_html, render_text

__all__ = [
    "EmailTemplate",
    "account_action_email",
    "notification_email",
    "render_html",
    "render_text",
    "verification_email",
    "workflow_email",
]
