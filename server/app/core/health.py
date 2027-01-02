import asyncio
from collections.abc import Awaitable, Callable
from time import monotonic

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.integrations.object_storage import get_object_storage
from app.integrations.object_storage.exceptions import ObjectStorageError
from app.modules.files.services.scanning import ClamAVScanner

router = APIRouter(prefix="/health", tags=["health"])
PROBE_SECONDS = 5
DATABASE_TIMEOUT_SECONDS = 5


class Probe:
    """Share one dependency check between callers so requests cannot multiply it."""

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.result: dict[str, object] = {}
        self.expires_at = 0.0

    async def get(
        self, check: Callable[[], Awaitable[dict[str, object]]]
    ) -> dict[str, object]:
        async with self.lock:
            if monotonic() >= self.expires_at:
                self.result = await check()
                self.expires_at = monotonic() + PROBE_SECONDS
            return self.result


worker_probe = Probe()
ready_probe = Probe()


@router.get("/live")
async def live():
    return {"success": True, "message": None, "data": {"status": "alive"}}


async def check_worker(settings: Settings) -> dict[str, object]:
    """Report the dispatcher, every background worker and any email outage."""
    status = "disabled"
    parts: dict[str, object] = {}
    if settings.notifications_enabled:
        redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        try:
            (
                tick,
                maintenance,
                critical,
                regular,
                knowledge,
                delivery,
            ) = await asyncio.gather(
                *(
                    redis.get(f"{settings.notification_namespace}:{key}")
                    for key in (
                        "tick-healthy",
                        "maintenance-healthy",
                        "tick-email-critical-healthy",
                        "tick-email-healthy",
                        "knowledge-healthy",
                        "tick-email-delivery",
                    )
                )
            )
            parts = {
                "dispatcher": "healthy" if tick else "stale",
                "maintenance_worker": "healthy" if maintenance else "stale",
                "critical_email_worker": "healthy" if critical else "stale",
                "regular_email_worker": "healthy" if regular else "stale",
                "knowledge_worker": "healthy" if knowledge else "stale",
                "email_delivery": delivery.decode() if delivery else "unknown",
            }
            # An unknown outcome means the delivery check itself is not running.
            if {"stale", "unknown"} & set(parts.values()):
                status = "stale"
            else:
                status = "failing" if delivery == b"failing" else "healthy"
        except (RedisError, OSError):
            status = "unavailable"
        finally:
            await redis.aclose()
    return {"status": status, **parts}


@router.get("/worker")
async def worker(settings: Settings = Depends(get_settings)):
    result = await worker_probe.get(lambda: check_worker(settings))
    return JSONResponse(
        status_code=200 if result["status"] in {"healthy", "disabled"} else 503,
        content=result,
        headers={"Cache-Control": "no-store"},
    )


async def check_ready(db: AsyncSession, settings: Settings) -> dict[str, object]:
    database = "healthy"
    storage = "disabled"
    scanner = "disabled"
    try:
        async with asyncio.timeout(DATABASE_TIMEOUT_SECONDS):
            await db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - Driver failures must produce safe readiness 503s.
        database = "unavailable"
    if settings.storage_enabled:
        try:
            await get_object_storage().health_check(settings.s3_private_bucket or "")
            storage = "healthy"
        except ObjectStorageError:
            storage = "unavailable"
        if settings.clamav_host:
            clamav = ClamAVScanner(
                settings.clamav_host,
                settings.clamav_port,
                settings.clamav_timeout_seconds,
            )
            scanner = "healthy" if await clamav.healthy() else "unavailable"
    return {
        "database": database,
        "storage": storage,
        "scanner": scanner,
        "files_enabled": settings.storage_enabled,
    }


@router.get("/ready")
async def ready(
    db: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)
):
    result = await ready_probe.get(lambda: check_ready(db, settings))
    healthy = "unavailable" not in result.values()
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"success": True, "message": None, "data": result}
        if healthy
        else {"detail": result},
        headers={"Cache-Control": "no-store"},
    )
