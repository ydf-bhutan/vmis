import uuid
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

AccountNotice = Literal[
    "PASSWORD_CHANGED",
    "TWO_FACTOR_ON",
    "TWO_FACTOR_OFF",
    "EMAIL_REPLACED",
    "DEACTIVATED",
    "REACTIVATED",
    "DELETED_BY_ADMIN",
    "DELETED_BY_OWNER",
    "USERNAME_CHANGED",
    "RECOVERY_CODE_USED",
]


class EmailInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class TransactionalContent(EmailInput):
    subject: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=100000)
    html: str | None = Field(
        default=None,
        max_length=100000,
        deprecated=True,
        description="Legacy input accepted for compatibility. Outbound HTML is generated from text using the shared VMIS template.",
    )

    @field_validator("subject")
    @classmethod
    def safe_subject(cls, value: str):
        if any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Subject cannot contain control characters")
        return value


class VerificationContext(EmailInput):
    verification_id: uuid.UUID
    user_id: uuid.UUID


class AccountActionContext(EmailInput):
    token_id: uuid.UUID


class AccountNoticeContext(EmailInput):
    notice: AccountNotice
    occurred_at: AwareDatetime


class WorkflowContext(EmailInput):
    event_id: uuid.UUID


class ReviewDigestContext(EmailInput):
    event_ids: list[uuid.UUID] = Field(min_length=1)


class EventReminderContext(EmailInput):
    message_ids: list[uuid.UUID] = Field(min_length=1)


class DecisionDigestContext(EmailInput):
    event_ids: list[uuid.UUID] = Field(min_length=1)


class EventUpdateContext(EmailInput):
    event_id: uuid.UUID
    message_ids: list[uuid.UUID] = Field(min_length=1)
