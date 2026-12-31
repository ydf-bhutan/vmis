import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import EmailStr, Field

from app.modules.emails.schemas.context import EmailInput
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
