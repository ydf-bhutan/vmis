"""One Redis Pub/Sub connection per API process, multiplexed over online user channels."""

import asyncio
import logging
import uuid
from collections import defaultdict

from fastapi import HTTPException
from redis.asyncio import Redis

from app.core.config import get_settings

logger = logging.getLogger("vmis.notifications")


class NotificationHub:
    def __init__(self) -> None:
        self.clients: dict[uuid.UUID, set[asyncio.Queue[str]]] = defaultdict(set)
        self.task: asyncio.Task[None] | None = None
        self.commands: asyncio.Queue[tuple[str, uuid.UUID]] = asyncio.Queue()

    async def attach(self, user_id: uuid.UUID):
        if (
            len(self.clients.get(user_id, ()))
            >= get_settings().notification_max_streams_per_user
        ):
            raise HTTPException(429, "Too many notification streams for this account")
        queue: asyncio.Queue[str] = asyncio.Queue(
            maxsize=1
        )  # Coalesce hints for slow clients.
        self.clients[user_id].add(queue)
        self.commands.put_nowait(("subscribe", user_id))
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self.run(), name="vmis-notification-hub")
        return queue

    async def detach(self, user_id, queue):
        self.clients[user_id].discard(queue)
        if not self.clients[user_id]:
            self.clients.pop(user_id, None)
            self.commands.put_nowait(("unsubscribe", user_id))

    async def run(self):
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
                        if self.clients:
                            await pubsub.subscribe(
                                *[prefix + str(uid) for uid in self.clients]
                            )
                        while True:
                            while not self.commands.empty():
                                action, uid = self.commands.get_nowait()
                                if action == "subscribe" and uid in self.clients:
                                    await pubsub.subscribe(prefix + str(uid))
                                elif (
                                    action == "unsubscribe" and uid not in self.clients
                                ):
                                    await pubsub.unsubscribe(prefix + str(uid))
                            if not self.clients:
                                await asyncio.sleep(0.5)
                                continue
                            message = await pubsub.get_message(
                                ignore_subscribe_messages=True, timeout=0.5
                            )
                            if message and message["type"] == "message":
                                uid = uuid.UUID(
                                    message["channel"].decode().removeprefix(prefix)
                                )
                                for queue in self.clients.get(uid, ()):
                                    if queue.empty():
                                        queue.put_nowait("changed")
                except asyncio.CancelledError:
                    raise
                except Exception:  # noqa: BLE001 - Reconnect without exposing broker connection details.
                    logger.warning("notification_realtime_reconnecting")
                    await asyncio.sleep(2)
        finally:
            await redis.aclose()

    async def close(self):
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        self.task = None
        self.clients.clear()


hub = NotificationHub()
