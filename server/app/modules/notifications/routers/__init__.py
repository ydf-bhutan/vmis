import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from time import monotonic
from typing import Literal

from anyio import CancelScope
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.types import Receive, Scope, Send

from app.core.config import get_settings
from app.core.rate_limit import get_limiter
from app.db.session import get_db, get_session_factory
from app.modules.audit.capture import capture
from app.modules.emails.models import EmailJob
from app.modules.notifications.models import (
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.notifications.repositories import (
    inbox_statement,
    list_inbox,
    mark_all_read,
    read_inbox_rows,
    unread_count,
)
from app.modules.notifications.schemas import (
    NotificationRead,
    NotificationSend,
    PreferenceUpdate,
    ReadAll,
    ReadUpdate,
)
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.realtime import hub
from app.modules.notifications.services.stream_leases import (
    RENEW_SECONDS,
    NotificationLease,
)
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import (
    mutation,
    now,
    require_actor_permission,
)
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(tags=["Notifications"])


class NotificationStreamResponse(StreamingResponse):
    def __init__(
        self, events: AsyncIterator[str], cleanup: Callable[[], Awaitable[None]]
    ) -> None:
        super().__init__(
            events,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )
        self.cleanup = cleanup

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            # Also clean up when sending response headers fails or the client
            # disconnects before iteration starts.
            with CancelScope(shield=True):
                await self.cleanup()


@router.get("/api/v1/me/notifications")
async def inbox(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(20, ge=1, le=100),
    cursor: str | None = Query(None, max_length=300),
    unread_only: bool = False,
):
    data, meta = await list_inbox(db, user.id, limit, cursor, unread_only)
    return {
        "success": True,
        "message": "Notifications retrieved",
        "data": data,
        "meta": meta,
    }


@router.get("/api/v1/me/notifications/unread-count", response_model=ApiResponse[dict])
async def count(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return ApiResponse(data={"count": await unread_count(db, user.id)})


@router.post("/api/v1/me/notifications/read-all", response_model=ApiResponse[dict])
async def read_all(
    data: ReadAll | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    async with mutation(db):
        changed = await mark_all_read(db, user.id, up_to=data.up_to if data else None)
    return ApiResponse(data={"updated": changed})


@router.get(
    "/api/v1/me/notification-preferences", response_model=ApiResponse[list[dict]]
)
async def preferences(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    rows = {
        row.category: row
        for row in await db.scalars(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user.id
            )
        )
    }
    return ApiResponse(
        data=[
            {
                "category": category,
                "in_app": rows[category].in_app if category in rows else True,
                "email": rows[category].email if category in rows else True,
            }
            for category in ("WORKFLOW", "EVENT", "RECOGNITION")
        ]
    )


@router.put(
    "/api/v1/me/notification-preferences/{category}", response_model=ApiResponse[dict]
)
async def preference(
    category: Literal["WORKFLOW", "EVENT", "RECOGNITION"],
    data: PreferenceUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    async with mutation(db):
        await db.execute(
            insert(NotificationPreference)
            .values(
                id=uuid.uuid4(), user_id=user.id, category=category, **data.model_dump()
            )
            .on_conflict_do_update(
                constraint="uq_notification_preference",
                set_={**data.model_dump(), "updated_at": now()},
            )
        )
    return ApiResponse(data={"category": category, **data.model_dump()})


@router.get("/api/v1/me/notifications/stream")
async def stream(request: Request):
    # A normal yield-based get_db dependency would hold its transaction/connection
    # for the life of the stream. Authenticate explicitly and close it first.
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Missing bearer token")
    settings = get_settings()
    async with get_session_factory()() as db:
        actor = await get_current_user(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=token),
            db,
            settings,
            request=request,
        )
        user_id = actor.id

    limiter = get_limiter(request)
    lease = await NotificationLease.acquire(limiter, user_id) if limiter else None
    try:
        queue = await hub.attach(user_id)
    except BaseException:
        if lease:
            with CancelScope(shield=True):
                await lease.release()
        raise

    async def events() -> AsyncIterator[str]:
        verified = now()
        renew_at = monotonic() + RENEW_SECONDS
        yield "event: connected\ndata: {}\n\n"
        while not await request.is_disconnected():
            if lease and monotonic() >= renew_at:
                if not await lease.renew():
                    return
                renew_at = monotonic() + RENEW_SECONDS
            if (now() - verified).total_seconds() >= 30:
                try:
                    async with get_session_factory()() as db:
                        await get_current_user(
                            HTTPAuthorizationCredentials(
                                scheme="Bearer", credentials=token
                            ),
                            db,
                            settings,
                        )
                except HTTPException:
                    yield "event: session-expired\ndata: {}\n\n"
                    return
                verified = now()
            try:
                hint = await asyncio.wait_for(queue.get(), RENEW_SECONDS)
                yield f"event: notifications.changed\ndata: {hint.encode()}\n\n"
            except TimeoutError:
                yield ": heartbeat\n\n"

    async def cleanup() -> None:
        try:
            await hub.detach(user_id, queue)
        finally:
            if lease:
                await lease.release()

    return NotificationStreamResponse(events(), cleanup)


@router.patch(
    "/api/v1/me/notifications/{identifier}/read",
    response_model=ApiResponse[NotificationRead],
)
async def read_one(
    identifier: uuid.UUID,
    data: ReadUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    async with mutation(db):
        row = await db.scalar(
            inbox_statement(user.id)
            .where(NotificationReceipt.id == identifier)
            .with_for_update(of=NotificationReceipt)
        )
        if row is None:
            raise HTTPException(404, "Notification not found")
        row.read_at = now() if data.is_read else None
        [result] = await read_inbox_rows(db, [row])
    return ApiResponse(data=result)


@router.delete(
    "/api/v1/me/notifications/{identifier}", response_model=ApiResponse[None]
)
async def dismiss(
    identifier: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    async with mutation(db):
        row = await db.scalar(
            select(NotificationReceipt)
            .where(
                NotificationReceipt.id == identifier,
                NotificationReceipt.user_id == user.id,
                NotificationReceipt.in_app.is_(True),
            )
            .with_for_update()
        )
        if row is None:
            raise HTTPException(404, "Notification not found")
        row.dismissed_at = row.dismissed_at or now()
    return ApiResponse(data=None, message="Notification dismissed")


@router.post(
    "/api/v1/admin/notifications", status_code=201, response_model=ApiResponse[dict]
)
async def send_notification(
    data: NotificationSend,
    actor=Depends(require_actor_permission("notifications.send")),
    db: AsyncSession = Depends(get_db),
):
    actor.require("notifications.send")
    async with mutation(db):
        result = await NotificationService(db).send(data)
        new_recipients = result.pop("new_recipients")
        if result.pop("recorded"):
            # The title and body stay in the message.
            await capture(
                db,
                actor_user_id=actor.user_id,
                actor_roles=actor.roles,
                action="NOTIFICATION_SENT",
                entity_type="notification_message",
                entity_id=result["message_id"],
                changes={
                    "type": data.type,
                    "category": data.category,
                    "channels": sorted(data.channels),
                    "recipient_count": new_recipients,
                    "in_app_count": result["in_app"],
                    "email_count": result["email"],
                    "skipped_count": result["skipped_recipients"],
                },
            )
    return ApiResponse(data=result, message="Notification recorded for delivery")


@router.get("/api/v1/admin/notifications/stats", response_model=ApiResponse[dict])
async def stats(
    actor=Depends(require_actor_permission("notifications.manage")),
    db: AsyncSession = Depends(get_db),
):
    actor.require("notifications.manage")
    jobs = {
        status: total
        for status, total in await db.execute(
            select(EmailJob.status, func.count()).group_by(EmailJob.status)
        )
    }
    return ApiResponse(
        data={
            "email_jobs": jobs,
            "pending_events": await db.scalar(
                select(func.count())
                .select_from(WorkflowEvent)
                .where(WorkflowEvent.processed_at.is_(None))
            ),
            "oldest_pending_event": await db.scalar(
                select(func.min(WorkflowEvent.created_at)).where(
                    WorkflowEvent.processed_at.is_(None)
                )
            ),
            "pending_realtime_signals": await db.scalar(
                select(func.count())
                .select_from(NotificationReceipt)
                .where(
                    NotificationReceipt.in_app.is_(True),
                    NotificationReceipt.signaled_at.is_(None),
                )
            ),
        }
    )
