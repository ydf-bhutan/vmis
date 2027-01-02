from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.models import EmailJob
from app.modules.emails.repositories import jobs as repositories
from app.modules.emails.schemas.context import (
    AccountActionContext,
    AccountNoticeContext,
    DecisionDigestContext,
    EmailInput,
    EventReminderContext,
    EventUpdateContext,
    ReviewDigestContext,
    TransactionalContent,
    VerificationContext,
    WorkflowContext,
)
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.notifications.schemas.notification import NotificationContext

CONTEXT_TYPES: dict[str, type[EmailInput | NotificationContext]] = {
    "ACCOUNT_ACTION": AccountActionContext,
    "TRANSACTIONAL": TransactionalContent,
    "EMAIL_VERIFICATION": VerificationContext,
    "WORKFLOW_NOTIFICATION": WorkflowContext,
    "NOTIFICATION": NotificationContext,
    "REVIEW_DIGEST": ReviewDigestContext,
    "EVENT_REMINDER": EventReminderContext,
    "DECISION_DIGEST": DecisionDigestContext,
    "EVENT_UPDATE": EventUpdateContext,
    "REVIEW_REMINDER": ReviewDigestContext,
    "ACCOUNT_NOTICE": AccountNoticeContext,
}


class EmailService:
    """Queue within the caller's transaction; never commit or contact SMTP here."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def enqueue(self, data: EmailEnqueue) -> EmailJob:
        normalized = (
            CONTEXT_TYPES[data.template_name]
            .model_validate(data.context)
            .model_dump(mode="json")
        )
        return await repositories.enqueue(
            self.db, data.model_copy(update={"context": normalized})
        )

    async def enqueue_many(self, items: list[EmailEnqueue]) -> list[EmailJob]:
        if len(items) > 500:
            raise ValueError("Email batches are limited to 500 recipients")
        normalized = [
            data.model_copy(
                update={
                    "context": CONTEXT_TYPES[data.template_name]
                    .model_validate(data.context)
                    .model_dump(mode="json")
                }
            )
            for data in items
        ]
        return await repositories.enqueue_many(self.db, normalized)
