"""Emails for notifications."""

from dataclasses import replace

from app.modules.emails.templates.formatting import EmailTemplate
from app.modules.emails.templates.workflow import Copy


def notification_email(
    subject: str,
    text: str,
    action_url: str | None = None,
    action_label: str = "View in VMIS",
) -> EmailTemplate:
    return EmailTemplate(
        subject=subject,
        title=subject,
        paragraphs=tuple(text.replace("\r\n", "\n").split("\n\n")),
        action_url=action_url,
        action_label=action_label,
    )


CANCEL_PLACE_STEP = "If you can no longer attend, cancel your registration in VMIS so that someone else can take your place."


ROLE_NOTE = "You received this email because your access to VMIS has changed. It cannot be turned off."


# `paragraphs` follow the saved message, which stays authoritative for its facts.
NOTIFICATION_COPY = {
    "EVENT_WAITLIST_PROMOTED": Copy(
        "A place opened for you",
        ("Please check the details below and make sure that you can still attend.",),
        "View event details",
        ("Add the date to your calendar and plan your travel.", CANCEL_PLACE_STEP),
    ),
    "EVENT_ATTENDANCE_SCAN_REMINDER": Copy(
        "Your event is coming up",
        (
            "Please check the details below and plan your travel so that you arrive on time.",
        ),
        "View event details",
        (
            "Scan the event QR code when you arrive to check in.",
            "Scan it again before you leave to check out, so that your participation is recorded.",
            CANCEL_PLACE_STEP,
        ),
        "On the day",
    ),
    "EVENT_DETAILS_UPDATED": Copy(
        "Event details have changed",
        (
            "You are registered for this event, so please check the latest details below.",
        ),
        "View updated event",
        ("Compare the date, time and place with your plans.", CANCEL_PLACE_STEP),
    ),
    "EVENT_CHANGE_REJECTED": Copy(
        "Your event changes were not approved",
        ("The published event stays as it was. The details below are still current.",),
        "View event",
        (
            "Read the reviewer comment above.",
            "If the change is still needed, edit the event and send it for approval again.",
        ),
    ),
    "EVENT_CANCELLED": Copy(
        "An event has been cancelled",
        (
            "We are sorry for the change to your plans. Please do not travel for this event.",
        ),
        "Browse other events",
        (
            "You do not need to cancel your registration.",
            "Look for another event in VMIS and register if one interests you.",
        ),
    ),
    "EVENT_REPORT_RETURN": Copy(
        "Your event report needs corrections",
        ("It has not been rejected. You can correct it and send it for review again.",),
        "Open report",
        (
            "Open the report in VMIS and read the reason.",
            "Make the corrections, then submit it again.",
        ),
    ),
    "EVENT_APPROVED": Copy(
        "Your event is approved",
        ("Thank you for organising this opportunity for volunteers.",),
        "View event",
        (
            "Open the event and check that all the details are correct.",
            "Follow registrations in VMIS as volunteers sign up.",
        ),
    ),
    "EVENT_REJECTED": Copy(
        "Your event was not approved",
        ("You can still update the event and send it for approval again.",),
        "View event",
        (
            "Open the event and read the reviewer comment, if there is one.",
            "Update the details, then submit the event again.",
        ),
    ),
    "EVENT_CERTIFICATES_REJECTED": Copy(
        "Your certificate request was not approved",
        ("Open the event in VMIS to check the request.",),
        "View event",
    ),
    "COORDINATOR_ASSIGNED": Copy(
        "You are now a coordinator",
        ("Thank you for taking on this role.",),
        "Open my dashboard",
        (
            "Check your dashboard for the tools that come with your new role. If you do not see them, log out and log in again.",
            "If you were not expecting this, contact YDF.",
        ),
        note=ROLE_NOTE,
    ),
    "COORDINATOR_ENDED": Copy(
        "Your coordinator role has ended",
        (
            "You can no longer see or review its records. Your account and your own volunteering records stay the same.",
            "Thank you for the time you gave to this role.",
        ),
        "Open my dashboard",
        ("If you think this is a mistake, contact YDF.",),
        note=ROLE_NOTE,
    ),
    "ROLE_CHANGED": Copy(
        "Your VMIS role has changed",
        ("What you can see and do in VMIS may be different now.",),
        "Open my dashboard",
        (
            "If you do not see the change, log out and log in again.",
            "If you were not expecting this, contact YDF.",
        ),
        note=ROLE_NOTE,
    ),
    "MEMBERSHIP_REMOVED": Copy(
        "Your affiliation has ended",
        ("Your account and your own volunteering records stay the same.",),
        "View my affiliations",
        (
            "Check whether you still have a primary Organization / Institution.",
            "If you think this is a mistake, contact its coordinator or YDF.",
        ),
    ),
    "CERTIFICATE_READY": Copy(
        "Your certificate is ready",
        (
            "Congratulations, and thank you for your time and effort. Your certificate recognises the part you played.",
        ),
        "View my certificate",
        (
            "Select the button above and log in if you are asked to.",
            "Download your certificate and keep a copy for your records.",
            "Anyone can check it is genuine by scanning its QR code or entering its certificate ID on the verification page.",
        ),
    ),
    "CERTIFICATE_REVOKED": Copy(
        "Your certificate was revoked",
        (
            "A revoked certificate is no longer valid, and the verification page now shows it as revoked.",
            "If you think this is a mistake, contact the event coordinator or YDF.",
        ),
        "View details",
    ),
}


def with_notification_copy(
    template: EmailTemplate, kind: str, facts: tuple[tuple[str, str], ...] = ()
) -> EmailTemplate:
    """Add guidance to system notices; other types keep exactly their own wording."""
    copy = NOTIFICATION_COPY.get(kind)
    if not copy:
        return template
    return replace(
        template,
        title=copy.title,
        paragraphs=(*template.paragraphs, *copy.paragraphs),
        preheader=template.paragraphs[0],
        facts=facts,
        steps=copy.steps,
        steps_title=copy.steps_title,
        action_label=copy.action_label,
        note=copy.note,
    )
