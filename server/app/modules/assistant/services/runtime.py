"""Worker-scoped resources for assistant streaming."""

import asyncio
import logging
from http.cookiejar import CookieJar

import httpx
from redis.asyncio import Redis

from app.core.config import Settings
from app.modules.assistant.services.observability import VimoObservability


class _NoResponseCookies(CookieJar):
    def extract_cookies(self, response, request):
        # A shared client must not carry one provider response's cookies into
        # another user's request to the same provider.
        return None


class AssistantRuntime:
    def __init__(self, settings: Settings):
        self.observability = VimoObservability(settings)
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

    async def close(self) -> None:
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
