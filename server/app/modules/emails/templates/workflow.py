"""Emails about applications, requests and reviews."""

from dataclasses import dataclass
from urllib.parse import quote

from app.modules.emails.templates.formatting import PREFERENCES_NOTE, EmailTemplate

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


def review_path(domain: str, reference: str, *, psea: bool = False) -> str:
    path = REVIEW_PATHS[domain]
    if psea or domain in RECORD_REVIEW_DOMAINS:
        path += f"/{quote(reference, safe='')}{REVIEW_QUERIES.get(domain, '')}"
    return path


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
