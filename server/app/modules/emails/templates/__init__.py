"""Shared VMIS email copy and presentation; transport remains in EmailService."""

from app.modules.emails.templates.account import (
    account_action_email,
    account_notice_email,
    verification_email,
)
from app.modules.emails.templates.digests import (
    decision_digest_email,
    review_digest_email,
)
from app.modules.emails.templates.events import event_facts, event_reminders_email
from app.modules.emails.templates.formatting import EmailTemplate
from app.modules.emails.templates.layout import inline_images, render_html, render_text
from app.modules.emails.templates.notifications import (
    notification_email,
    with_notification_copy,
)
from app.modules.emails.templates.workflow import workflow_email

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
