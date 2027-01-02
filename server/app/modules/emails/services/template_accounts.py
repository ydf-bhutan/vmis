import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.models import EmailJob
from app.modules.emails.schemas.context import AccountNoticeContext
from app.modules.users.models import User, UserProfile, UserStatus


class SuppressedEmail(Exception):
    """A queued email is no longer valid or authorized to send."""


async def first_name(db: AsyncSession, user_id: uuid.UUID | None) -> str | None:
    if user_id is None:
        return None
    row = (
        await db.execute(
            select(UserProfile.first_name, UserProfile.full_name).where(
                UserProfile.user_id == user_id
            )
        )
    ).one_or_none()
    words = ((row.first_name or row.full_name or "") if row else "").split()
    return words[0] if words else None


def require_current_account(user: User | None, job: EmailJob) -> None:
    """Only the account's present owner is emailed, with three narrow exceptions.

    A deactivated or deleted account is told so, and a replaced address is told
    once. None of these emails has a link, code or private details.
    """
    notice = (
        AccountNoticeContext.model_validate(job.context).notice
        if job.template_name == "ACCOUNT_NOTICE"
        else None
    )
    about_deletion = notice in {"DELETED_BY_ADMIN", "DELETED_BY_OWNER"}
    if user is None or (user.deleted_at is not None) != about_deletion:
        raise SuppressedEmail("RECIPIENT_CHANGED")
    same_address = user.email == job.recipient_email
    if notice == "EMAIL_REPLACED":
        current = not same_address  # Nothing to tell if it was changed back.
    elif about_deletion:
        current = same_address
    elif notice == "DEACTIVATED":
        current = same_address and user.status == UserStatus.DEACTIVATED
    elif job.template_name == "ACCOUNT_ACTION":
        current = same_address and user.status in {
            UserStatus.ACTIVE,
            UserStatus.PENDING,
        }
    else:
        current = same_address and user.status == UserStatus.ACTIVE
    if not current:
        raise SuppressedEmail("RECIPIENT_CHANGED")
