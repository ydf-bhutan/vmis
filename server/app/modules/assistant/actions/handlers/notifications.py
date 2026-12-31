"""Inbox housekeeping the user can confirm from chat."""

from pydantic import BaseModel, ConfigDict

from app.core.config import Settings
from app.modules.assistant.actions.base import (
    ActionHandler,
    ActionOutcome,
    ActionPreview,
    ActionRejected,
)
from app.modules.notifications.repositories import inbox as notification_repo
from app.modules.onboarding.services.common import mutation


class NoArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MarkNotificationsRead(ActionHandler[NoArguments]):
    kind = "notifications.mark_all_read"
    tool_name = "request_mark_notifications_read"
    description = "Offer to mark all of the user's unread notifications as read."
    arguments = NoArguments
    audited = False

    async def prepare(self, db, actor, arguments):
        unread = await notification_repo.unread_count(db, actor.user_id)
        if not unread:
            raise ActionRejected("You have no unread notifications.")
        return ActionPreview(
            title="Mark notifications as read",
            summary=f"{unread} unread notification{'s' if unread != 1 else ''} "
            "will be marked as read.",
            confirm_label="Mark as read",
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        async with mutation(db):
            changed = await notification_repo.mark_all_read(db, actor.user_id)
        return ActionOutcome(
            f"Marked {changed} notification{'s' if changed != 1 else ''} as read.",
            "/dashboard/notifications",
            "Notifications",
        )
