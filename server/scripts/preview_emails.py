"""Render synthetic HTML/text previews without reading configuration or sending mail.

Run from server/: python -m scripts.preview_emails
"""

import argparse
import base64
import json
from dataclasses import replace
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from app.modules.emails.templates import (
    account_action_email,
    account_notice_email,
    event_facts,
    event_reminders_email,
    inline_images,
    notification_email,
    render_html,
    render_text,
    review_digest_email,
    verification_email,
    with_notification_copy,
    workflow_email,
)
from app.modules.emails.templates.account import ACCOUNT_NOTICES
from app.modules.emails.templates.notifications import NOTIFICATION_COPY
from app.modules.emails.templates.workflow import WORKFLOW_LABELS
from app.modules.emails.templates.formatting import EmailTemplate

FRONTEND = "https://vmis.example.test"
EVENT_TEXT = {
    "EVENT_WAITLIST_PROMOTED": 'You are now registered for "Community clean-up day". Your place was confirmed from the waitlist.',
    "EVENT_ATTENDANCE_SCAN_REMINDER": "This is a reminder that Community clean-up day starts on Saturday, 31 October 2026 at 9:00 AM (Bhutan time).",
    "EVENT_DETAILS_UPDATED": '"Clean-up day" is now called "Community clean-up day".',
    "EVENT_CHANGE_REJECTED": 'YDF did not approve your proposed changes to "Community clean-up day". Reviewer comment: Please keep the original date.',
    "EVENT_CANCELLED": 'The event "Community clean-up day" was cancelled. Reason: Heavy rain is forecast.',
    "EVENT_REPORT_RETURN": 'Your report for "Community clean-up day" needs corrections. Open it to read the reason.',
    "EVENT_APPROVED": 'YDF approved your event "Community clean-up day". It is now published.',
    "EVENT_REJECTED": 'YDF rejected your event "Community clean-up day". Reviewer comment: Please add a safety plan.',
    "EVENT_CERTIFICATES_REJECTED": 'Your certificate request for "Community clean-up day" was rejected. Reason: Attendance is incomplete.',
    "COORDINATOR_ASSIGNED": "An administrator made you the Dzongkhag coordinator for Thimphu.",
    "COORDINATOR_ENDED": "You are no longer the Dzongkhag coordinator for Thimphu.",
    "MEMBERSHIP_REMOVED": "You are no longer a member of Example Community School.",
    "CERTIFICATE_READY": 'Your certificate for "Community clean-up day" is ready to download.',
    "CERTIFICATE_REVOKED": 'Your certificate for "Community clean-up day" was revoked. Reason: Attendance was recorded in error.',
}


def preview_html(template: EmailTemplate) -> str:
    """Inline the attached images, because a browser cannot resolve `cid:` links."""
    html = render_html(template, FRONTEND)
    for name, data in inline_images().items():
        encoded = base64.b64encode(data).decode()
        html = html.replace(f"cid:{name}@vmis", f"data:image/png;base64,{encoded}")
    return html


def samples() -> dict[str, EmailTemplate]:
    expiry = datetime(2026, 10, 30, 11, 51, tzinfo=UTC)
    frontend = FRONTEND
    link = (
        frontend + "/set-password?token=synthetic-preview-token-not-a-real-credential"
    )
    templates = {
        "verification-code": verification_email("001234", expiry),
        "account-invitation": account_action_email("INVITATION", link, expiry),
        "password-reset": account_action_email("RECOVERY", link, expiry),
        "system-notification": notification_email(
            "An update to your VMIS account",
            "There is an update to your account. Sign in to VMIS to view the details.",
            frontend + "/dashboard/notifications",
        ),
        "event-notification": notification_email(
            "Your event details have changed",
            "The details of an event you registered for have changed.\n\nCheck the latest time and location before you travel.",
            frontend + "/dashboard/my-participation",
        ),
        "recognition-notification": notification_email(
            "An update to your recognition record",
            "There is an update to your recognition record. Open VMIS to view the details.",
            frontend + "/dashboard/notifications",
        ),
        "transactional-message": notification_email(
            "A message from VMIS",
            "A new message is available in your account.\n\nSign in to read it when convenient.",
            frontend + "/dashboard",
        ),
    }
    facts = event_facts(
        "Community clean-up day",
        datetime(2026, 10, 31, 3, 0, tzinfo=UTC),
        datetime(2026, 10, 31, 7, 0, tzinfo=UTC),
        "Asia/Thimphu",
        "IN_PERSON",
        "Clock Tower Square",
        "Thimphu",
    )
    for kind in NOTIFICATION_COPY:
        templates[kind.lower().replace("_", "-")] = with_notification_copy(
            notification_email(
                kind.replace("_", " ").capitalize(),
                EVENT_TEXT[kind],
                frontend + "/dashboard/volunteer-events",
            ),
            kind,
            facts if kind.startswith("EVENT_") else (),
        )
    for notice in ACCOUNT_NOTICES:
        templates[f"account-{notice.lower().replace('_', '-')}"] = account_notice_email(
            notice, expiry
        )
    for domain in WORKFLOW_LABELS:
        for action in (
            "SUBMITTED",
            "RESUBMITTED",
            "APPROVED",
            "VERIFIED",
            "REVISION_REQUESTED",
            "REJECTED",
            "CANCELLED",
            "REVIEW_REQUIRED",
        ):
            key = f"{domain.replace('_', '-')}-{action.lower().replace('_', '-')}"
            templates[key] = workflow_email(
                domain, action, "11111111-2222-4333-8444-555555555555", frontend
            )
    afternoon = event_facts(
        "Tree planting",
        datetime(2026, 10, 31, 8, 0, tzinfo=UTC),
        datetime(2026, 10, 31, 10, 0, tzinfo=UTC),
        "Asia/Thimphu",
        "IN_PERSON",
        "Coronation Park",
        "Thimphu",
    )
    templates["event-reminders"] = event_reminders_email(
        [
            (facts, frontend + "/dashboard/volunteer-events/1"),
            (afternoon, frontend + "/dashboard/volunteer-events/2"),
        ]
    )
    reference = "11111111-2222-4333-8444-555555555555"
    templates["review-digest"] = review_digest_email(
        [
            ("organization_membership", reference, False),
            ("volunteer_application", reference, False),
            ("volunteer_consent", reference, False),
            ("volunteer_consent", "synthetic-2", False),
        ],
        frontend,
    )
    templates["review-reminder"] = review_digest_email(
        [
            ("event_submission", reference, False),
            ("volunteer_consent", reference, False),
            ("volunteer_consent", "synthetic-2", False),
        ],
        frontend,
        reminder=True,
    )
    return {
        key: value if key == "verification-code" else replace(value, first_name="Tashi")
        for key, value in templates.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("tmp/email-previews"))
    destination = parser.parse_args().output
    destination.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name, template in samples().items():
        (destination / f"{name}.html").write_text(
            preview_html(template), encoding="utf-8"
        )
        (destination / f"{name}.txt").write_text(
            render_text(template, FRONTEND), encoding="utf-8"
        )
        manifest.append(
            {"name": name, "subject": template.subject, "title": template.title}
        )
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    links = "".join(
        f'<li style="margin:12px 0"><a href="{item["name"]}.html">{escape(item["subject"])}</a> · <a href="{item["name"]}.txt">Plain text</a></li>'
        for item in manifest
    )
    (destination / "index.html").write_text(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>VMIS email previews</title><body style="max-width:800px;margin:40px auto;padding:0 20px;font:15px/1.6 Arial,sans-serif"><h1>VMIS email previews</h1><p>Synthetic examples only. Links and codes are not valid credentials. No emails have been sent.</p><ul>{links}</ul></body></html>',
        encoding="utf-8",
    )
    print(f"Rendered {len(manifest)} synthetic email templates in {destination}")


if __name__ == "__main__":
    main()
