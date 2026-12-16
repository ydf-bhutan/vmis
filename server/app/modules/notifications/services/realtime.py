"""One Redis Pub/Sub connection per API process, multiplexed over online user channels."""

import asyncio
import logging
import uuid
from collections import defaultdict

from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.rate_limit import limited

logger = logging.getLogger("vmis.notifications")


class NotificationHub:
    def __init__(self) -> None:
        self.clients: dict[uuid.UUID, set[asyncio.Queue[str]]] = defaultdict(set)
        self.task: asyncio.Task[None] | None = None

    async def attach(self, user_id: uuid.UUID) -> asyncio.Queue[str]:
        if (
            len(self.clients.get(user_id, ()))
            >= get_settings().notification_max_streams_per_user
        ):
            raise limited(10)
        queue: asyncio.Queue[str] = asyncio.Queue(
            maxsize=1
        )  # Coalesce hints for slow clients.
        self.clients[user_id].add(queue)
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self.run(), name="vmis-notification-hub")
        return queue

    async def detach(self, user_id: uuid.UUID, queue: asyncio.Queue[str]) -> None:
        local = self.clients.get(user_id)
        if local is None:
            return
        local.discard(queue)
        if not local:
            self.clients.pop(user_id, None)

    def hint(self, user_id: uuid.UUID) -> None:
        for queue in self.clients.get(user_id, ()):
            if queue.empty():
                queue.put_nowait("changed")

    async def run(self) -> None:
        settings = get_settings()
        prefix = f"{settings.notification_namespace}:notifications:"
        redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=2,
            socket_timeout=5,
        )
        reconnected = False
        try:
            while True:
                try:
                    async with redis.pubsub() as pubsub:
                        subscribed: set[uuid.UUID] = set()
                        while True:
                            # Reconcile from current consumers so connection churn
                            # during a Redis outage cannot queue stale commands.
                            current = set(self.clients)
                            added, removed = current - subscribed, subscribed - current
                            if added:
                                await pubsub.subscribe(
                                    *(prefix + str(uid) for uid in added)
                                )
                            if removed:
                                await pubsub.unsubscribe(
                                    *(prefix + str(uid) for uid in removed)
                                )
                            subscribed = current
                            if reconnected and subscribed:
                                # Hints published while disconnected are lost, so
                                # ask every open client to refresh its inbox once.
                                for uid in subscribed:
                                    self.hint(uid)
                                reconnected = False
                            if not subscribed:
                                await asyncio.sleep(0.5)
                                continue
                            message = await pubsub.get_message(
                                ignore_subscribe_messages=True, timeout=0.5
                            )
                            if message and message["type"] == "message":
                                uid = uuid.UUID(
                                    message["channel"].decode().removeprefix(prefix)
                                )
                                self.hint(uid)
                except asyncio.CancelledError:
                    raise
                except Exception:  # noqa: BLE001 - Reconnect without exposing broker connection details.
                    logger.warning("notification_realtime_reconnecting")
                    reconnected = True
                    await asyncio.sleep(2)
        finally:
            await redis.aclose()

    async def close(self) -> None:
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        self.task = None
        self.clients.clear()


hub = NotificationHub()
