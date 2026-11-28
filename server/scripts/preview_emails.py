"""Render synthetic HTML/text previews without reading configuration or sending mail.

Run from server/: python -m scripts.preview_emails
"""

import argparse
import json
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from app.modules.emails.templates import (
    account_action_email,
    notification_email,
    render_html,
    render_text,
    verification_email,
    workflow_email,
)
from app.modules.emails.templates.content import WORKFLOW_LABELS, EmailTemplate


def samples() -> dict[str, EmailTemplate]:
    expiry = datetime(2026, 10, 30, 11, 51, tzinfo=UTC)
    frontend = "https://vmis.example.test"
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
    return templates


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("tmp/email-previews"))
    destination = parser.parse_args().output
    destination.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name, template in samples().items():
        (destination / f"{name}.html").write_text(
            render_html(template), encoding="utf-8"
        )
        (destination / f"{name}.txt").write_text(
            render_text(template), encoding="utf-8"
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
