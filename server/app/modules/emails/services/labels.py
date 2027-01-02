"""Plain words for the people who look after email, instead of template and error codes."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.models import EmailJob
from app.modules.emails.schemas.job import EmailJobRead
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import display_name

TEST_KEY = "test-email:"

DESCRIPTIONS = {
    "TRANSACTIONAL": "General message",
    "EMAIL_VERIFICATION": "Verification code",
    "WORKFLOW_NOTIFICATION": "Application or review update",
    "ACCOUNT_ACTION": "Invitation or password reset",
    "NOTIFICATION": "Notification",
    "REVIEW_DIGEST": "Review requests",
    "EVENT_REMINDER": "Event reminder",
    "DECISION_DIGEST": "Decisions on submissions",
    "EVENT_UPDATE": "Event changes",
    "REVIEW_REMINDER": "Review reminder",
    "ACCOUNT_NOTICE": "Account security notice",
}

PROBLEMS = {
    "SMTP_AUTH_ERROR": "The mail server did not accept the VMIS username or password. Check them in Email Settings.",
    "SMTP_SENDER_REJECTED": "The mail server did not accept the From address. Check it in Email Settings.",
    "SMTP_RECIPIENT_REJECTED": "The mail server did not accept this person's address. Check it for mistakes.",
    "SMTP_DAILY_LIMIT": "The mail account reached its daily sending limit.",
    "SMTP_THROTTLED": "The mail server asked VMIS to send more slowly.",
    "SMTP_UNREACHABLE": "VMIS could not connect to the mail server.",
    "SMTP_UNAVAILABLE": "The connection to the mail server was lost.",
    "SMTP_TEMPORARY": "The mail server could not take the email at that time.",
    "SMTP_REJECTED": "The mail server refused this email.",
    "RATE_LIMITED": "The VMIS sending limit was reached.",
    "INVALID_MESSAGE": "VMIS could not prepare this email. Tell your system administrator if it happens again.",
    "ATTEMPTS_EXHAUSTED": "VMIS tried several times and stopped.",
}
UNKNOWN_PROBLEM = "The email could not be sent."


def problem(code: str | None) -> str | None:
    return PROBLEMS.get(code, UNKNOWN_PROBLEM) if code else None


def description(job: EmailJob) -> str:
    if job.idempotency_key.startswith(TEST_KEY):
        return "Test email"
    return DESCRIPTIONS.get(job.template_name, "Email")


async def read_jobs(db: AsyncSession, jobs: Sequence[EmailJob]) -> list[EmailJobRead]:
    names = dict(
        (
            await db.execute(
                select(User.id, display_name())
                .outerjoin(UserProfile, UserProfile.user_id == User.id)
                .where(
                    User.id.in_(
                        {job.recipient_user_id for job in jobs if job.recipient_user_id}
                    )
                )
            )
        )
        .tuples()
        .all()
    )
    return [
        EmailJobRead.model_validate(job).model_copy(
            update={
                "recipient_name": names.get(job.recipient_user_id)
                if job.recipient_user_id
                else None,
                "description": description(job),
                "problem": UNKNOWN_PROBLEM
                if job.status == "FAILED" and not job.last_error_code
                else problem(job.last_error_code),
            }
        )
        for job in jobs
    ]
