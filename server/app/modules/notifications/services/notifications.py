"""Bounded, transactional fanout for email, in-app, or both; caller owns commit."""

import hashlib
import json
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services.queue import EmailService
from app.modules.notifications.models import (
    NotificationMessage,
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.users.models import User, UserStatus


def fingerprint(
    data: NotificationSend, workflow_event_id: uuid.UUID | None = None
) -> str:
    content = data.model_dump(mode="json", exclude={"recipient_ids", "idempotency_key"})
    content["channels"] = sorted(content["channels"])
    content["workflow_event_id"] = str(workflow_event_id) if workflow_event_id else None
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


class NotificationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def send(
        self,
        data: NotificationSend,
        *,
        workflow_event_id: uuid.UUID | None = None,
        queue_email: bool = True,
        urgent: bool = False,
    ) -> dict:
        """Set queue_email=False when the caller groups the email itself."""
        digest = fingerprint(data, workflow_event_id)
        values = data.model_dump(exclude={"recipient_ids"})
        values.update(
            id=uuid.uuid4(), fingerprint=digest, workflow_event_id=workflow_event_id
        )
        await self.db.execute(
            insert(NotificationMessage)
            .values(**values)
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
        )
        message = await self.db.scalar(
            select(NotificationMessage).where(
                NotificationMessage.idempotency_key == data.idempotency_key
            )
        )
        assert message
        if message.fingerprint != digest:
            raise HTTPException(
                409, "Idempotency key already belongs to different notification content"
            )
        users = list(
            await self.db.scalars(
                select(User).where(
                    User.id.in_(data.recipient_ids),
                    User.status == UserStatus.ACTIVE,
                    User.deleted_at.is_(None),
                )
            )
        )
        prefs = {
            p.user_id: p
            for p in await self.db.scalars(
                select(NotificationPreference).where(
                    NotificationPreference.user_id.in_(data.recipient_ids),
                    NotificationPreference.category == data.category,
                )
            )
        }
        receipts, mails = [], []
        for user in users:
            preference = prefs.get(user.id)
            in_app = "IN_APP" in data.channels and (
                data.category == "SYSTEM" or not preference or preference.in_app
            )
            email = "EMAIL" in data.channels and (
                data.category == "SYSTEM" or not preference or preference.email
            )
            if not in_app and not email:
                continue
            receipts.append(
                {
                    "id": uuid.uuid4(),
                    "message_id": message.id,
                    "user_id": user.id,
                    "in_app": in_app,
                }
            )
            if email and queue_email:
                mails.append(
                    EmailEnqueue(
                        recipient_email=user.email,
                        recipient_user_id=user.id,
                        template_name="NOTIFICATION",
                        context={"message_id": str(message.id)},
                        idempotency_key=f"notification:{message.id}:user:{user.id}:email",
                        workflow_event_id=workflow_event_id,
                        urgent=urgent,
                    )
                )
        added = 0
        if receipts:
            added = len(
                (
                    await self.db.scalars(
                        insert(NotificationReceipt)
                        .values(receipts)
                        .on_conflict_do_nothing(constraint="uq_notification_recipient")
                        .returning(NotificationReceipt.id)
                    )
                ).all()
            )
        jobs = await EmailService(self.db).enqueue_many(mails) if mails else []
        if jobs:
            by_user = {job.recipient_user_id: job.id for job in jobs}
            # One UPDATE per bounded set, rather than per-recipient network calls.
            from sqlalchemy import Uuid, case, literal, update

            await self.db.execute(
                update(NotificationReceipt)
                .where(
                    NotificationReceipt.message_id == message.id,
                    NotificationReceipt.user_id.in_(by_user),
                )
                .values(
                    email_job_id=case(
                        *[
                            (
                                NotificationReceipt.user_id == uid,
                                literal(job_id, type_=Uuid()),
                            )
                            for uid, job_id in by_user.items()
                        ]
                    )
                )
            )
        return {
            "message_id": message.id,
            "eligible_recipients": len(users),
            "in_app": sum(1 for row in receipts if row["in_app"]),
            "email": len(mails),
            "skipped_recipients": len(data.recipient_ids) - len(users),
            # A replay of the same request adds neither a message nor recipients.
            "recorded": message.id == values["id"] or added > 0,
            "new_recipients": added,
        }

    async def send_many(
        self, data: NotificationSend, recipient_ids, *, urgent: bool = False
    ):
        """Async iterable of IDs; one bounded chunk at a time in caller's transaction."""
        chunk = []
        async for user_id in recipient_ids:
            chunk.append(user_id)
            if len(chunk) == 500:
                yield await self.send(
                    data.model_copy(update={"recipient_ids": chunk}), urgent=urgent
                )
                chunk = []
        if chunk:
            yield await self.send(
                data.model_copy(update={"recipient_ids": chunk}), urgent=urgent
            )
