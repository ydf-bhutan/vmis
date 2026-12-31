"""What reached the user: in-app notifications and announcements for their audience."""

from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.modules.announcements.repositories import announcements as announcement_repo
from app.modules.announcements.services import (
    announcement_views as announcement_service,
)
from app.modules.announcements.services.announcement_rules import retrieve
from app.modules.announcements.services.audience import actor_scope, in_audience
from app.modules.announcements.services.sanitizer import visible_text
from app.modules.assistant.agent.context import AgentContext, live_actor
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools.common import (
    clip,
    internal_path,
    link,
    local_time,
    vimo_tool,
)
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.notifications.repositories import inbox as notification_repo


class NotificationQuery(BaseModel):
    unread_only: bool = True
    limit: int = Field(default=8, ge=1, le=15)


class AnnouncementQuery(BaseModel):
    limit: int = Field(default=5, ge=1, le=10)


class AnnouncementLookup(BaseModel):
    announcement_id: UUID = Field(
        description="The announcement_id returned by read_announcements."
    )


def build_notifications(context: AgentContext):
    async def run(unread_only: bool, limit: int):
        async with live_actor(context, Capability.PERSONAL) as actor:
            items, page = await notification_repo.list_inbox(
                actor.db, actor.user_id, limit, None, unread_only
            )
            unread = await notification_repo.unread_count(actor.db, actor.user_id)
        return {
            "unread_count": unread,
            "notifications": [
                {
                    "title": item.title,
                    "message": clip(item.body, 300),
                    "category": item.category,
                    "received": local_time(item.created_at),
                    "read": item.read_at is not None,
                    "link": (
                        link("Open", path)
                        if (path := internal_path(item.action_path))
                        else None
                    ),
                }
                for item in items
            ],
            "more": page["has_more"],
            "inbox_page": link("Notifications", "/dashboard/notifications"),
        }

    return vimo_tool(
        context,
        name="check_my_notifications",
        description=(
            "Read the user's in-app notifications, newest first. Use it for 'what did "
            "I miss' questions."
        ),
        args_schema=NotificationQuery,
        run=run,
    )


def build_announcements(context: AgentContext):
    async def run(limit: int):
        async with live_actor(context, Capability.PERSONAL) as actor:
            files = FileService(actor.db, context.settings)
            scope = await actor_scope(
                files, FileActor(actor.user_id, actor.permissions)
            )
            since = await announcement_repo.unread_since(actor.db, actor.user_id)
            count, _, pinned, recent = await announcement_repo.feed(
                actor.db, actor.user_id, scope, since=since, limit=limit
            )
            rows = [*pinned, *recent]
            receipts = await announcement_repo.receipts(
                actor.db, actor.user_id, [row.id for row in rows]
            )
            summaries = [
                await announcement_service.summary(
                    actor.db,
                    row,
                    include_management=False,
                    is_unread=announcement_service.counts_as_unread(
                        row, receipts.get(row.id), since
                    ),
                )
                for row in rows
            ]
        return {
            "unread_count": count,
            "announcements": [
                {
                    "announcement_id": item.id,
                    "title": item.title,
                    "excerpt": item.excerpt,
                    "published": local_time(item.publish_at),
                    "pinned": item.is_pinned,
                    "unread": item.is_unread,
                    "link": link(
                        "Read announcement", f"/dashboard/announcements/{item.id}"
                    ),
                }
                for item in summaries
            ],
            "announcements_page": link("Announcements", "/dashboard/announcements"),
        }

    return vimo_tool(
        context,
        name="read_announcements",
        description=(
            "Read the latest and pinned announcements published to the user's "
            "audience, with unread status."
        ),
        args_schema=AnnouncementQuery,
        run=run,
    )


def build_announcement(context: AgentContext):
    async def run(announcement_id: UUID):
        async with live_actor(context, Capability.PERSONAL) as actor:
            row = await retrieve(actor.db, announcement_id)
            # Readers only: managing announcements does not make one theirs.
            if not await in_audience(
                FileService(actor.db, context.settings),
                FileActor(actor.user_id, actor.permissions),
                row,
            ):
                raise HTTPException(404, "Announcement not found")
            return {
                "title": row.title,
                "content": clip(visible_text(row.content), 6000),
                "published": local_time(row.published_at),
                "attachments": len(row.attachments),
                "link": link("Read announcement", f"/dashboard/announcements/{row.id}"),
            }

    return vimo_tool(
        context,
        name="read_announcement",
        description=(
            "Read the full text of one announcement to summarize it or answer a "
            "question about it. Attachments are counted, not read."
        ),
        args_schema=AnnouncementLookup,
        run=run,
    )


SPECS = (
    ToolSpec("check_my_notifications", Capability.PERSONAL, build_notifications),
    ToolSpec("read_announcements", Capability.PERSONAL, build_announcements),
    ToolSpec("read_announcement", Capability.PERSONAL, build_announcement),
)
