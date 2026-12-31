"""Purpose-specific, plain-language copy, shared by HTML and text email parts."""

import re
from dataclasses import dataclass, replace
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from app.modules.announcements.services.sanitizer import visible_text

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
WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
PREFERENCES_NOTE = (
    "You can choose which emails you receive on the Notifications page in VMIS."
)


@dataclass(frozen=True)
class EmailTemplate:
    subject: str
    title: str
    paragraphs: tuple[str, ...]
    preheader: str = "An update from VMIS, Bhutan Youth Development Fund."
    action_url: str | None = None
    action_label: str = "View in VMIS"
    note: str = (
        "For your privacy, full details are shown only after you log in to VMIS."
    )
    code: str | None = None
    code_hint: str | None = None
    link_fallback: bool = False
    first_name: str | None = None
    facts: tuple[tuple[str, str], ...] = ()
    items: tuple[tuple[str, str], ...] = ()
    steps_title: str = "What to do next"
    steps: tuple[str, ...] = ()

    @property
    def greeting(self) -> str:
        return f"Hello {self.first_name}," if self.first_name else "Hello,"


def _time(value: datetime) -> str:
    return f"{value.hour % 12 or 12}:{value.minute:02d} {'AM' if value.hour < 12 else 'PM'}"


def _date(value: datetime) -> str:
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def _long_date(value: datetime) -> str:
    return f"{WEEKDAYS[value.weekday()]}, {_date(value)}"


def event_start(value: datetime, timezone_name: str) -> str:
    local = value.astimezone(ZoneInfo(timezone_name))
    zone = "Bhutan time" if timezone_name == "Asia/Thimphu" else timezone_name
    return f"{_long_date(local)} at {_time(local)} ({zone})"


def readable_expiry(value: datetime) -> str:
    """Explicit business timezone, no seconds/microseconds or locale-dependent date."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Email expiry must include a timezone")
    local = value.astimezone(ZoneInfo("Asia/Thimphu"))
    return f"{_time(local)} on {_date(local)} (Bhutan time)"


def verification_email(code: str, expires_at: datetime) -> EmailTemplate:
    if not re.fullmatch(r"[0-9]{6}", code):
        raise ValueError("Verification email requires six numeric digits")
    return EmailTemplate(
        subject="Your VMIS verification code",
        title="Verify your email address",
        preheader="Enter your code in VMIS to finish verifying your email address.",
        paragraphs=(
            "Thank you for joining VMIS. To confirm that this email address belongs to you, enter the code below on the verification page you already have open.",
        ),
        code=code,
        code_hint=f"This code works once and expires at {readable_expiry(expires_at)}. If it expires, you can request a new one on the verification page.",
        note="Do not share this code. YDF staff will not ask you for it. If you did not request it, you can ignore this email.",
    )


def account_action_email(
    purpose: str, action_url: str, expires_at: datetime
) -> EmailTemplate:
    hint = f"This link works once and expires at {readable_expiry(expires_at)}."
    if purpose == "INVITATION":
        return EmailTemplate(
            subject="You're invited to join VMIS",
            title="Welcome to VMIS",
            preheader="Your account is ready. Choose a password to get started.",
            paragraphs=(
                "You have been invited to join VMIS, the Volunteer Management Information System of Bhutan Youth Development Fund (YDF).",
                "VMIS is where Young Volunteers In Action is organised. You can use it to keep your profile up to date, follow events and receive updates from YDF.",
                "Your account is ready. Choose a password to finish setting it up.",
            ),
            action_url=action_url,
            action_label="Set up my account",
            code_hint=hint,
            steps_title="Getting started",
            steps=(
                "Select the button above and choose a password.",
                "Log in with this email address and your new password.",
                "Check your profile and add any missing details.",
            ),
            note="If you were not expecting this invitation, you can ignore this email. Your account will not be activated until you choose a password.",
            link_fallback=True,
        )
    if purpose != "RECOVERY":
        raise ValueError("Unknown account email purpose")
    return EmailTemplate(
        subject="Reset your VMIS password",
        title="Reset your password",
        preheader="Use this secure link to choose a new password for your VMIS account.",
        paragraphs=(
            "We received a request to reset the password for the VMIS account linked to this email address.",
            "To continue, select the button below and choose a new password. Use one that you do not use on any other website.",
        ),
        action_url=action_url,
        action_label="Reset my password",
        code_hint=hint,
        note="If you did not request a password reset, ignore this email. Your password will stay the same.",
        link_fallback=True,
    )


ACCOUNT_CONTACT = "contact YDF straight away"
RESET_PASSWORD = (
    'On the VMIS login page, choose "Forgot password" and set a new password.'
)
# Kind: (title, what happened, steps to take).
ACCOUNT_NOTICES = {
    "PASSWORD_CHANGED": (
        "Your VMIS password was changed",
        "The password for your VMIS account was changed. You have been logged out on every device, so use the new password the next time you log in.",
        (RESET_PASSWORD, f"Then {ACCOUNT_CONTACT}."),
    ),
    "TWO_FACTOR_ON": (
        "Two-factor authentication is on",
        "Two-factor authentication was turned on for your VMIS account. You now need a code from your authenticator app each time you log in.",
        (
            RESET_PASSWORD,
            f"Then {ACCOUNT_CONTACT}, because you may not be able to log in.",
        ),
    ),
    "TWO_FACTOR_OFF": (
        "Two-factor authentication is off",
        "Two-factor authentication was turned off for your VMIS account. You now need only your password to log in.",
        (
            RESET_PASSWORD,
            "Turn two-factor authentication on again in your settings.",
            f"Then {ACCOUNT_CONTACT}.",
        ),
    ),
    "EMAIL_REPLACED": (
        "Your VMIS email address was changed",
        "An administrator changed the email address of your VMIS account. This address can no longer be used to log in, and VMIS will not send any more email here.",
        (f"If you did not ask for this change, {ACCOUNT_CONTACT}.",),
    ),
    "DEACTIVATED": (
        "Your VMIS account was deactivated",
        "An administrator deactivated your VMIS account. You cannot log in while it is deactivated. Your records are kept.",
        (f"If you think this is a mistake, {ACCOUNT_CONTACT}.",),
    ),
    "REACTIVATED": (
        "Your VMIS account is active again",
        "An administrator reactivated your VMIS account. You can log in again as before.",
        (
            'If you have forgotten your password, choose "Forgot password" on the VMIS login page.',
        ),
    ),
    "DELETED_BY_ADMIN": (
        "Your VMIS account was deleted",
        "An administrator deleted your VMIS account, so you can no longer log in. YDF keeps some records of your past activities.",
        (f"If you think this is a mistake, {ACCOUNT_CONTACT}.",),
    ),
    "DELETED_BY_OWNER": (
        "Your VMIS account was deleted",
        "Your VMIS account was deleted from its security settings, so you can no longer log in. YDF keeps some records of your past activities.",
        (f"{ACCOUNT_CONTACT[:1].upper()}{ACCOUNT_CONTACT[1:]}.",),
    ),
    "USERNAME_CHANGED": (
        "Your VMIS username was changed",
        "An administrator changed the username of your VMIS account. The old username no longer works. You can still log in with this email address.",
        (
            "Your new username is shown in your account settings.",
            f"If you did not expect this change, {ACCOUNT_CONTACT}.",
        ),
    ),
    "RECOVERY_CODE_USED": (
        "A recovery code was used to log in",
        "Someone logged in to your VMIS account with one of your recovery codes instead of your authenticator app. That code cannot be used again.",
        (
            RESET_PASSWORD,
            "Turn two-factor authentication off and on again in your settings, so that you get new recovery codes.",
            f"Then {ACCOUNT_CONTACT}.",
        ),
    ),
}
# The person normally did these, so the email is a check that it really was them.
OWN_ACCOUNT_CHANGES = {
    "PASSWORD_CHANGED",
    "TWO_FACTOR_ON",
    "TWO_FACTOR_OFF",
    "DELETED_BY_OWNER",
    "RECOVERY_CODE_USED",
}


def account_notice_email(notice: str, occurred_at: datetime) -> EmailTemplate:
    """No button, code or link: people should never sign in from a security email."""
    title, summary, steps = ACCOUNT_NOTICES[notice]
    own_change = notice in OWN_ACCOUNT_CHANGES
    return EmailTemplate(
        subject=title,
        title=title,
        preheader=summary,
        paragraphs=(
            summary,
            *(("If this was you, you do not need to do anything.",) * own_change),
        ),
        facts=(("When", readable_expiry(occurred_at)),),
        steps=steps,
        steps_title="If this was not you" if own_change else "What to do next",
        note="This is a security message about your account, so it cannot be turned off. YDF staff will never ask you for your password or codes.",
    )


PSEA_LABEL = "PSEA certificate"
WORKFLOW_LABELS = {
    "portfolio_record": "skill or achievement submission",
    "organization_request": "Organization / Institution request",
    "coordinator_application": "coordinator application",
    "volunteer_consent": "consent submission",
    "volunteer_application": "volunteer application",
    "organization_membership": "Organization / Institution affiliation",
    "event_submission": "event",
    "certificate_request": "certificate request",
    "event_change": "event change request",
    "event_report": "event report",
    "public_profile": "public coordinator profile",
    "testimonial": "testimonial",
    "programme_report": "cluster programme report",
}
REVIEW_PATHS = {
    "portfolio_record": "/dashboard/skills-achievements-review",
    "organization_request": "/dashboard/organization-requests",
    "coordinator_application": "/dashboard/coordinator-applications",
    "volunteer_consent": "/dashboard/volunteer-consents",
    "volunteer_application": "/dashboard/volunteer-applications",
    "organization_membership": "/dashboard/organization-memberships",
    "event_submission": "/dashboard/events",
    "certificate_request": "/dashboard/certificate-requests",
    "event_change": "/dashboard/events",
    "event_report": "/dashboard/events",
    "public_profile": "/dashboard/coordinators/public-profiles",
    "testimonial": "/dashboard/testimonials",
    "programme_report": "/dashboard/reports/documents?view=district",
}
REVIEW_QUERIES = {"event_report": "?tab=report", "public_profile": "?preview=1"}
REVIEW_LISTS = {"event_report": "/dashboard/events/reports"}
# These review pages open one record; the others open the queue.
RECORD_REVIEW_DOMAINS = {
    "organization_membership",
    "volunteer_application",
    "event_submission",
    "certificate_request",
    "event_change",
    "event_report",
    "public_profile",
    "testimonial",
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


EVENTS_STEP = "Browse upcoming events and register for the ones that interest you."
APPROVED_STEPS = {
    "portfolio_record": (
        "Open your skills and achievements in VMIS to see the entry.",
        "Add others whenever you have something new to share.",
    ),
    "organization_request": (
        "Open your request in VMIS to see the decision.",
        "Approval does not make you a coordinator. If you would like that role, submit a separate coordinator application.",
    ),
    "coordinator_application": (
        "Open your application in VMIS to see the decision and your assignment.",
        "Check your dashboard for the tools that come with your new role. If you do not see them, log out and log in again.",
    ),
    "volunteer_consent": (
        "Open your participation page to check whether anything else is needed.",
        EVENTS_STEP,
    ),
    "volunteer_application": (
        "Check your profile for any participation requirements you still need to complete.",
        EVENTS_STEP,
        "Follow your registrations and attendance in My participation.",
    ),
    "organization_membership": (
        "Open your affiliations in VMIS to check the details.",
        "Keep them up to date if you change or leave your Organization / Institution.",
    ),
}
WAITING_STEPS = (
    "You do not need to do anything while it is being reviewed.",
    "We will email you when there is a decision or if changes are needed.",
    "You can check its progress in VMIS at any time.",
)
REVISION_STEPS = (
    "Open your submission in VMIS and read the reviewer feedback.",
    "Update the details you were asked to change.",
    "Check everything once more, then resubmit it for review.",
)


@dataclass(frozen=True)
class Copy:
    title: str
    paragraphs: tuple[str, ...]
    action_label: str
    steps: tuple[str, ...] = ()
    steps_title: str = "What to do next"
    note: str = PREFERENCES_NOTE


def _owner_copy(domain: str, action: str, label: str) -> Copy:
    approved = () if label == PSEA_LABEL else APPROVED_STEPS.get(domain, ())
    if domain == "volunteer_application" and action == "APPROVED":
        return Copy(
            "Your volunteer application is approved",
            (
                "Congratulations! Your application to volunteer with Young Volunteers In Action has been reviewed and approved.",
                "Thank you for giving your time to support young people and communities in Bhutan. We are glad to have you with us.",
            ),
            "View my profile",
            approved,
        )
    match action:
        case "SUBMITTED":
            return Copy(
                f"We received your {label}",
                (
                    f"Thank you. Your {label} has reached us and is now waiting for review.",
                ),
                "View submission",
                WAITING_STEPS,
            )
        case "RESUBMITTED":
            return Copy(
                f"We received your updated {label}",
                (
                    f"Thank you for making the changes. Your updated {label} is now waiting to be reviewed again.",
                ),
                "View submission",
                WAITING_STEPS,
            )
        case "APPROVED" | "VERIFIED":
            outcome = action.lower()
            return Copy(
                f"Your {label} is {outcome}",
                (f"Good news! Your {label} has been reviewed and {outcome}.",),
                "View details",
                approved,
            )
        case "PUBLISHED":
            return Copy(
                f"Your {label} is on your profile",
                (
                    f"Your {label} was added to your profile.",
                    "Verification is not required under the current settings, so this entry has not been reviewed.",
                ),
                "View my entry",
            )
        case "REVISION_REQUESTED":
            return Copy(
                f"Your {label} needs changes",
                (
                    f"A reviewer has checked your {label} and asked for some changes before it can be approved.",
                    "It has not been rejected. The reviewer feedback in VMIS explains what to update.",
                ),
                "View feedback",
                REVISION_STEPS,
            )
        case "REJECTED":
            return Copy(
                f"Your {label} was not approved",
                (
                    f"Thank you for the time you put into your {label}. After review, it was not approved.",
                    "We know this may be disappointing. Open VMIS to read the reviewer feedback and see any next steps that are available to you.",
                ),
                "View feedback",
            )
        case "CANCELLED":
            return Copy(
                f"Your {label} was cancelled",
                (
                    f"Your {label} has been cancelled and will not be reviewed any further.",
                    "If you did not expect this, please contact us.",
                ),
                "View details",
            )
    return Copy(
        f"There is an update to your {label}",
        (f"There is an update to your {label}. Open VMIS to see what has changed.",),
        "View update",
    )


def _review_copy(label: str) -> Copy:
    article = "An" if label[0] in "AEIOaeio" else "A"
    return Copy(
        f"{article} {label} needs your review",
        (
            f"{article} {label} has been submitted and is ready for your review.",
            "You received this email because it falls within your assigned scope. The person who submitted it will be told about your decision.",
        ),
        "Review submission",
        (
            "Open the submission and check the details and any attached files.",
            "Record your decision in VMIS.",
            "If something is missing, explain clearly what needs to change.",
        ),
    )


def sentence_case(value: str) -> str:
    return value[:1].upper() + value[1:]


def review_path(domain: str, reference: str, *, psea: bool = False) -> str:
    path = REVIEW_PATHS[domain]
    if psea or domain in RECORD_REVIEW_DOMAINS:
        path += f"/{quote(reference, safe='')}{REVIEW_QUERIES.get(domain, '')}"
    return path


def review_groups(items: list[tuple[str, str, bool]]) -> list[tuple[str, str]]:
    """Text and path for each kind of (domain, reference, is PSEA) review request."""
    groups: dict[tuple[str, bool], list[str]] = {}
    for domain, reference, psea in items:
        groups.setdefault((domain, psea), []).append(reference)
    links = []
    for (domain, psea), references in groups.items():
        label = PSEA_LABEL if psea else WORKFLOW_LABELS[domain]
        if len(references) == 1:
            path = review_path(domain, references[0], psea=psea)
            links.append((f"1 {label}", path))
        else:
            path = REVIEW_LISTS.get(domain, REVIEW_PATHS[domain])
            links.append((f"{len(references)} {label}s", path))
    return links


def waiting_title(count: int) -> str:
    if count == 1:
        return "1 item is still waiting for your review"
    return f"{count} items are still waiting for your review"


def review_digest_email(
    items: list[tuple[str, str, bool]], frontend_url: str, *, reminder: bool = False
) -> EmailTemplate:
    """One email for several review requests, or for those that have waited."""
    root = frontend_url.rstrip("/")
    title = (
        waiting_title(len(items))
        if reminder
        else f"You have {len(items)} items to review"
    )
    return EmailTemplate(
        subject=title,
        title=title,
        preheader="Some submissions have waited three days or more."
        if reminder
        else "New submissions are ready for your review in VMIS.",
        paragraphs=(
            "These submissions were sent for review three or more days ago, and the people who sent them are waiting for a decision. Select one to open it in VMIS.",
            "This is the only reminder you will receive about them.",
        )
        if reminder
        else (
            "These submissions are ready for your review. Select one to open it in VMIS.",
        ),
        items=tuple(
            (sentence_case(text.removeprefix("1 ")), root + path)
            for text, path in review_groups(items)
        ),
        action_url=root + "/dashboard/notifications",
        action_label="View my notifications",
        note=f"You received this email because these submissions fall within your assigned scope. {PREFERENCES_NOTE}",
    )


def decision_digest_email(
    decisions: list[EmailTemplate], frontend_url: str
) -> EmailTemplate:
    """One email for several decisions, each with its own title and link."""
    title = f"You have {len(decisions)} updates on your submissions"
    return EmailTemplate(
        subject=title,
        title=title,
        preheader="Decisions and next steps are ready for you in VMIS.",
        paragraphs=(
            "Your submissions have been reviewed. Select one to see the decision and any next steps.",
        ),
        items=tuple((item.title, str(item.action_url)) for item in decisions),
        action_url=frontend_url.rstrip("/") + "/dashboard/notifications",
        action_label="View my notifications",
        note=PREFERENCES_NOTE,
    )


def workflow_email(
    domain: str,
    action: str,
    reference: str,
    frontend_url: str,
    *,
    psea_required: bool = False,
    psea_review: bool = False,
) -> EmailTemplate:
    """`reference` only builds the link; record IDs are never shown to readers."""
    label = WORKFLOW_LABELS[domain]
    if psea_review or action.startswith("PSEA_"):
        label = PSEA_LABEL
        action = action.removeprefix("PSEA_")
    review = action == "REVIEW_REQUIRED"
    if review:
        copy = _review_copy(label)
    elif (
        label == WORKFLOW_LABELS["coordinator_application"]
        and action == "APPROVED"
        and psea_required
    ):
        copy = Copy(
            "Your coordinator application is approved",
            (
                "Good news! Your coordinator application has been reviewed and approved.",
                "There is one more step: please submit your PSEA (protection from sexual exploitation and abuse) certificate.",
            ),
            "Submit my certificate",
            (
                "Open My coordinator applications in VMIS.",
                "Submit your PSEA certificate.",
                "We will email you when it has been reviewed.",
            ),
        )
    else:
        copy = _owner_copy(domain, action, label)
    if review:
        path = review_path(domain, reference, psea=psea_review)
    elif label == PSEA_LABEL:
        path = f"/dashboard/my-coordinator-applications/{quote(reference, safe='')}"
    else:
        path = owner_workflow_path(domain, reference)
    return EmailTemplate(
        subject=copy.title,
        title=copy.title,
        paragraphs=copy.paragraphs,
        preheader=copy.paragraphs[0],
        steps=copy.steps,
        note=f"For your privacy, full details are shown only after you log in. {PREFERENCES_NOTE}",
        action_url=frontend_url.rstrip("/") + path,
        action_label=copy.action_label,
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


def event_reminders_email(
    events: list[tuple[tuple[tuple[str, str], ...], str]],
) -> EmailTemplate:
    """One reminder for several (facts, event link) pairs."""
    copy = NOTIFICATION_COPY["EVENT_ATTENDANCE_SCAN_REMINDER"]
    title = f"You have {len(events)} events coming up"
    items = []
    for facts, url in events:
        (_, name), *details = facts
        items.append(
            ("\n".join([name, *(f"{key}: {value}" for key, value in details)]), url)
        )
    return EmailTemplate(
        subject=title,
        title=title,
        preheader="Check the times and places for your upcoming events.",
        paragraphs=("This is a reminder of your upcoming events.", *copy.paragraphs),
        items=tuple(items),
        steps=(
            "Scan the event QR code when you arrive at each event to check in.",
            *copy.steps[1:],
        ),
        steps_title=copy.steps_title,
        note=PREFERENCES_NOTE,
    )


def event_facts(
    title: str,
    start_at: datetime | None,
    end_at: datetime | None,
    timezone_name: str,
    participation_format: str,
    venue_name: str | None,
    address: str | None,
) -> tuple[tuple[str, str], ...]:
    facts = [("Event", title)]
    if start_at:
        zone = ZoneInfo(timezone_name)
        start = start_at.astimezone(zone)
        end = end_at.astimezone(zone) if end_at else None
        zone_label = "Bhutan time" if timezone_name == "Asia/Thimphu" else timezone_name
        if end and end.date() != start.date():
            facts += [
                ("Starts", f"{_long_date(start)}, {_time(start)} ({zone_label})"),
                ("Ends", f"{_long_date(end)}, {_time(end)} ({zone_label})"),
            ]
        else:
            hours = f"{_time(start)} to {_time(end)}" if end else _time(start)
            facts += [
                ("Date", _long_date(start)),
                ("Time", f"{hours} ({zone_label})"),
            ]
    place = ", ".join(
        dict.fromkeys(
            text
            for part in (venue_name, address)
            # Places are saved as formatted text.
            if part and (text := " ".join(visible_text(part).split()))
        )
    )
    if participation_format == "VIRTUAL":
        place = "Online"
    elif participation_format == "HYBRID":
        place = f"{place}, or online" if place else "In person or online"
    if place:
        facts.append(("Place", place))
    return tuple(facts)
