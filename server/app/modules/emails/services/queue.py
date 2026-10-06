from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails import repositories
from app.modules.emails.models import EmailJob
from app.modules.emails.schemas import (
    AccountActionContext,
    EmailEnqueue,
    EmailInput,
    TransactionalContent,
    VerificationContext,
    WorkflowContext,
)

CONTEXT_TYPES: dict[str, type[EmailInput]] = {
    "ACCOUNT_ACTION": AccountActionContext,
    "TRANSACTIONAL": TransactionalContent,
    "EMAIL_VERIFICATION": VerificationContext,
    "WORKFLOW_NOTIFICATION": WorkflowContext,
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
