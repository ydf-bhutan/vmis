"""Purpose-specific, plain-language copy, shared by HTML and text email parts."""

import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@dataclass(frozen=True)
class EmailTemplate:
    subject: str
    title: str
    paragraphs: tuple[str, ...]
    preheader: str = "An update from VMIS, Bhutan Youth Development Fund."
    action_url: str | None = None
    action_label: str = "View in VMIS"
    note: str = "Sign in to VMIS to view private details."
    code: str | None = None
    code_hint: str | None = None
    reference: str | None = None
    link_fallback: bool = False


def readable_expiry(value: datetime) -> str:
    """Explicit business timezone, no seconds/microseconds or locale-dependent date."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Email expiry must include a timezone")
    local = value.astimezone(ZoneInfo("Asia/Thimphu"))
    time = f"{local.hour % 12 or 12}:{local.minute:02d} {'AM' if local.hour < 12 else 'PM'}"
    date = f"{local.day} {MONTHS[local.month - 1]} {local.year}"
    return f"{time} on {date} (Bhutan time)"


def verification_email(code: str, expires_at: datetime) -> EmailTemplate:
    if not re.fullmatch(r"[0-9]{6}", code):
        raise ValueError("Verification email requires six numeric digits")
    return EmailTemplate(
        subject="Your VMIS verification code",
        title="Verify your email address",
        preheader="Enter your verification code in VMIS to finish verifying your email.",
        paragraphs=(
            "Enter this code in VMIS to verify your email address. Return to the verification page you already have open.",
        ),
        code=code,
        code_hint=f"Use once before {readable_expiry(expires_at)}.",
        note="Do not share this code. If you did not request it, you can ignore this email.",
    )


def account_action_email(
    purpose: str, action_url: str, expires_at: datetime
) -> EmailTemplate:
    if purpose == "INVITATION":
        return EmailTemplate(
            subject="Set up your VMIS account",
            title="Welcome to VMIS",
            preheader="Your account is ready to set up. Choose a password to get started.",
            paragraphs=(
                "You have been invited to VMIS, the Volunteer Management Information System of Bhutan Youth Development Fund.",
                "Choose a password to finish setting up your account.",
            ),
            action_url=action_url,
            action_label="Set up my account",
            code_hint=f"This link works once and expires at {readable_expiry(expires_at)}.",
            note="If you were not expecting this invitation, you can ignore this email. Your account will not be activated until setup is complete.",
            link_fallback=True,
        )
    if purpose != "RECOVERY":
        raise ValueError("Unknown account email purpose")
    return EmailTemplate(
        subject="Reset your VMIS password",
        title="Reset your password",
        preheader="Use this secure link to choose a new password for your VMIS account.",
        paragraphs=(
            "We received a request to reset your VMIS password. Use the button below to choose a new password.",
        ),
        action_url=action_url,
        action_label="Reset my password",
        code_hint=f"This link works once and expires at {readable_expiry(expires_at)}.",
        note="If you did not request a password reset, ignore this email. Your password will stay the same.",
        link_fallback=True,
    )


WORKFLOW_LABELS = {
    "portfolio_record": "skill or achievement submission",
    "organization_request": "organization request",
    "coordinator_application": "coordinator application",
    "volunteer_consent": "consent submission",
    "volunteer_application": "volunteer application",
    "organization_membership": "organization affiliation",
}
REVIEW_PATHS = {
    "portfolio_record": "/dashboard/skills-achievements-review",
    "organization_request": "/dashboard/organization-requests",
    "coordinator_application": "/dashboard/coordinator-applications",
    "volunteer_consent": "/dashboard/volunteer-consents",
    "volunteer_application": "/dashboard/volunteer-applications",
    "organization_membership": "/dashboard/organization-memberships",
}
OWNER_PATHS = {
    "portfolio_record": "/dashboard/my-skills-achievements",
    "coordinator_application": "/dashboard/my-coordinator-applications",
    "organization_request": "/dashboard/my-organizations?tab=requests",
    "volunteer_consent": "/dashboard/profile/participation",
    "volunteer_application": "/dashboard/profile",
    "organization_membership": "/dashboard/my-organizations",
}


def owner_workflow_path(domain: str, reference: str) -> str:
    if domain == "organization_request":
        return f"/dashboard/my-organizations/requests/{quote(reference, safe='')}"
    return OWNER_PATHS.get(domain, "/dashboard/notifications")


def workflow_email(
    domain: str,
    action: str,
    reference: str,
    frontend_url: str,
    *,
    psea_required: bool = False,
    psea_review: bool = False,
) -> EmailTemplate:
    label = WORKFLOW_LABELS[domain]
    if psea_review or action.startswith("PSEA_"):
        label = "PSEA certificate"
        action = action.removeprefix("PSEA_")
    review = action == "REVIEW_REQUIRED"
    paragraphs: tuple[str, ...]
    if review:
        title = f"Review a {label}"
        paragraphs = (
            f"A {label} is ready for your review.",
            "Open VMIS to check the submission and record your decision within your assigned scope.",
        )
    else:
        statuses = {
            "SUBMITTED": (
                "received",
                "We have received your {label}. It is awaiting review. We will notify you when there is an update.",
            ),
            "RESUBMITTED": (
                "resubmitted",
                "Your updated {label} has been submitted for review. We will notify you when there is an update.",
            ),
            "APPROVED": (
                "approved",
                "Your {label} has been approved. Open VMIS to view the details.",
            ),
            "PUBLISHED": (
                "added to your profile",
                "Your {label} was added to your profile. Verification is not required under the current settings; this entry has not been reviewed.",
            ),
            "VERIFIED": (
                "verified",
                "Your {label} has been verified. Open VMIS to view your current participation requirements.",
            ),
            "REVISION_REQUESTED": (
                "needs changes",
                "Changes are needed to your {label}. Read the reviewer feedback in VMIS, update the requested details, and resubmit when you are ready.",
            ),
            "REJECTED": (
                "not approved",
                "Your {label} was not approved. Open VMIS to read the reviewer feedback and any available next steps.",
            ),
            "CANCELLED": (
                "cancelled",
                "Your {label} has been cancelled. No further review will take place for this submission.",
            ),
        }
        outcome, body = statuses.get(
            action,
            (
                "updated",
                "There is an update to your {label}. Open VMIS to view the details.",
            ),
        )
        title = f"{label} {outcome}"
        title = title[0].upper() + title[1:]
        paragraphs = (body.format(label=label),)
        if (
            domain == "coordinator_application"
            and action == "APPROVED"
            and psea_required
        ):
            paragraphs = (
                "Your coordinator application has been approved.",
                "Open My coordinator applications in VMIS to submit your PSEA certificate.",
            )
    return EmailTemplate(
        subject=f"VMIS: {title}",
        title=title,
        paragraphs=paragraphs,
        preheader=paragraphs[0],
        reference=reference,
        action_url=frontend_url.rstrip("/")
        + (
            f"{REVIEW_PATHS[domain]}/{quote(reference, safe='')}"
            if review
            and (
                domain in {"organization_membership", "volunteer_application"}
                or psea_review
            )
            else REVIEW_PATHS[domain]
            if review
            else f"/dashboard/my-coordinator-applications/{quote(reference, safe='')}"
            if label == "PSEA certificate"
            else owner_workflow_path(domain, reference)
        ),
        action_label="Review submission" if review else "View update",
    )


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
