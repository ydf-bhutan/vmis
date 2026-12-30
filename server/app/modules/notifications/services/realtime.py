"""One Redis Pub/Sub connection per API process, multiplexed over online user channels."""

import asyncio
import logging
import uuid
from collections import defaultdict

from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.rate_limit import limited
from app.modules.notifications.services.hints import Hint, decode, spread_for

logger = logging.getLogger("vmis.notifications")


class NotificationHub:
    def __init__(self) -> None:
        self.clients: dict[uuid.UUID, set[asyncio.Queue[Hint]]] = defaultdict(set)
        self.subscribed: set[uuid.UUID] = set()
        self.task: asyncio.Task[None] | None = None

    async def attach(self, user_id: uuid.UUID) -> asyncio.Queue[Hint]:
        if (
            len(self.clients.get(user_id, ()))
            >= get_settings().notification_max_streams_per_user
        ):
            raise limited(10)
        queue: asyncio.Queue[Hint] = asyncio.Queue(
            maxsize=1
        )  # Coalesce hints for slow clients.
        self.clients[user_id].add(queue)
        if user_id in self.subscribed:
            # Another tab already listens. Otherwise run() sends this first hint.
            queue.put_nowait(Hint())
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self.run(), name="vmis-notification-hub")
        return queue

    async def detach(self, user_id: uuid.UUID, queue: asyncio.Queue[Hint]) -> None:
        local = self.clients.get(user_id)
        if local is None:
            return
        local.discard(queue)
        if not local:
            self.clients.pop(user_id, None)

    def hint(self, user_id: uuid.UUID, hint: Hint) -> None:
        for queue in self.clients.get(user_id, ()):
            waiting = Hint() if queue.empty() else queue.get_nowait()
            queue.put_nowait(waiting.merge(hint))

    async def run(self) -> None:
        settings = get_settings()
        prefix = f"{settings.notification_namespace}:notifications:"
        redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=2,
            socket_timeout=5,
        )
        try:
            while True:
                try:
                    async with redis.pubsub() as pubsub:
                        while True:
                            # Reconcile from current consumers so connection churn
                            # during a Redis outage cannot queue stale commands.
                            current = set(self.clients)
                            added = current - self.subscribed
                            removed = self.subscribed - current
                            if added:
                                await pubsub.subscribe(
                                    *(prefix + str(uid) for uid in added)
                                )
                            if removed:
                                await pubsub.unsubscribe(
                                    *(prefix + str(uid) for uid in removed)
                                )
                            self.subscribed = current
                            # Hints published before this subscription are lost, so
                            # ask new and reconnected clients to refresh once.
                            for uid in added:
                                self.hint(uid, Hint(spread=spread_for(len(added))))
                            if not current:
                                await asyncio.sleep(0.5)
                                continue
                            message = await pubsub.get_message(
                                ignore_subscribe_messages=True, timeout=0.5
                            )
                            if message and message["type"] == "message":
                                uid = uuid.UUID(
                                    message["channel"].decode().removeprefix(prefix)
                                )
                                self.hint(uid, decode(message["data"]))
                except asyncio.CancelledError:
                    raise
                except Exception:  # noqa: BLE001 - Reconnect without exposing broker connection details.
                    logger.warning("notification_realtime_reconnecting")
                    await asyncio.sleep(2)
                finally:
                    self.subscribed = set()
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
