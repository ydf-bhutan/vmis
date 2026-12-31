"""Emails that gather several items."""

from app.modules.emails.templates.formatting import (
    PREFERENCES_NOTE,
    EmailTemplate,
    sentence_case,
)
from app.modules.emails.templates.workflow import (
    PSEA_LABEL,
    REVIEW_LISTS,
    REVIEW_PATHS,
    WORKFLOW_LABELS,
    review_path,
)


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
