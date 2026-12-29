"""Shared VMIS email copy and presentation; transport remains in EmailService."""

from app.modules.emails.templates.content import (
    EmailTemplate,
    account_action_email,
    account_notice_email,
    decision_digest_email,
    event_facts,
    event_reminders_email,
    notification_email,
    review_digest_email,
    verification_email,
    with_notification_copy,
    workflow_email,
)
from app.modules.emails.templates.layout import inline_images, render_html, render_text

__all__ = [
    "EmailTemplate",
    "account_action_email",
    "account_notice_email",
    "decision_digest_email",
    "event_facts",
    "event_reminders_email",
    "inline_images",
    "notification_email",
    "render_html",
    "render_text",
    "review_digest_email",
    "verification_email",
    "with_notification_copy",
    "workflow_email",
]
