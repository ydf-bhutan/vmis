"""Worker-scoped resources for assistant streaming."""

import asyncio
import logging
from collections.abc import Coroutine
from http.cookiejar import CookieJar
from typing import Any

import httpx
from redis.asyncio import Redis

from app.core.config import Settings
from app.modules.assistant.services.observability import VimoObservability

# Summaries each worker makes beside the replies people are waiting for.
MAX_BACKGROUND = 4


class _NoResponseCookies(CookieJar):
    def extract_cookies(self, response, request):
        # A shared client must not carry one provider response's cookies into
        # another user's request to the same provider.
        return None


class AssistantRuntime:
    def __init__(self, settings: Settings):
        self.observability = VimoObservability(settings)
        self._background: set[asyncio.Task[None]] = set()
        self.http = httpx.AsyncClient(
            timeout=httpx.Timeout(90.0, connect=10.0, pool=5.0),
            limits=httpx.Limits(
                max_connections=settings.vimo_http_max_connections,
                max_keepalive_connections=min(
                    settings.vimo_http_max_keepalive_connections,
                    settings.vimo_http_max_connections,
                ),
            ),
            follow_redirects=False,
            trust_env=False,
            cookies=_NoResponseCookies(),
        )
        self.redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=2,
            socket_timeout=2,
            health_check_interval=30,
            max_connections=settings.vimo_redis_max_connections,
        )

    @property
    def has_room(self) -> bool:
        return len(self._background) < MAX_BACKGROUND

    def run_in_background(self, work: Coroutine[Any, Any, None]) -> None:
        # The event loop keeps only weak references to its tasks.
        task = asyncio.create_task(work)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def close(self) -> None:
        tasks = list(self._background)
        for task in tasks:
            task.cancel()
        if tasks:
            # Unfinished summaries are made again after a later reply.
            await asyncio.wait(tasks, timeout=10)
        try:
            await self.http.aclose()
        finally:
            try:
                await self.redis.aclose()
            finally:
                try:
                    await asyncio.wait_for(
                        asyncio.to_thread(self.observability.close), timeout=10
                    )
                except Exception:  # noqa: BLE001 - telemetry cannot prevent shutdown.
                    logging.getLogger("uvicorn.error").warning(
                        "vimo_langfuse_shutdown_failed"
                    )
