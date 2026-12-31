import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)

from app.shared.workflow_schemas import Read

JobStatus = Literal["PENDING", "PROCESSING", "SENT", "FAILED", "CANCELLED"]
TemplateName = Literal[
    "TRANSACTIONAL",
    "EMAIL_VERIFICATION",
    "WORKFLOW_NOTIFICATION",
    "ACCOUNT_ACTION",
    "NOTIFICATION",
    "REVIEW_DIGEST",
    "EVENT_REMINDER",
    "DECISION_DIGEST",
    "EVENT_UPDATE",
    "REVIEW_REMINDER",
    "ACCOUNT_NOTICE",
]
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


class EmailEnqueue(EmailInput):
    recipient_email: EmailStr
    template_name: TemplateName
    context: dict[str, Any]
    idempotency_key: str = Field(min_length=1, max_length=200)
    recipient_user_id: uuid.UUID | None = None
    workflow_event_id: uuid.UUID | None = None
    # Overtakes routine email, for news that changes someone's plans.
    urgent: bool = False


class EmailJobRead(Read):
    recipient_email: str
    recipient_user_id: uuid.UUID | None
    workflow_event_id: uuid.UUID | None
    template_name: str
    status: JobStatus
    attempts: int
    available_at: datetime
    sent_at: datetime | None
    last_error_code: str | None
    # Added by services/labels.py: who it is for, what it is and what went wrong.
    recipient_name: str | None = None
    description: str = ""
    problem: str | None = None


class EmailQueueStats(EmailInput):
    counts: dict[str, int]
    oldest_pending_at: datetime | None
    outbox_counts: dict[str, int]
    oldest_undispatched_at: datetime | None
    email_enabled: bool
