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


@router.get("/live")
async def live():
    return {"success": True, "message": None, "data": {"status": "alive"}}


@router.get("/worker")
async def worker(settings: Settings = Depends(get_settings)):
    status = "disabled"
    if settings.notifications_enabled:
        redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        try:
            active = await redis.exists(
                f"{settings.notification_namespace}:tick-healthy"
            )
            status = "healthy" if active else "stale"
        except (RedisError, OSError):
            status = "unavailable"
        finally:
            await redis.aclose()
    return JSONResponse(
        status_code=200 if status in {"healthy", "disabled"} else 503,
        content={"status": status},
        headers={"Cache-Control": "no-store"},
    )


@router.get("/ready")
async def ready(
    db: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)
):
    database = "healthy"
    storage = "disabled"
    scanner = "disabled"
    try:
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
    healthy = database == "healthy" and "unavailable" not in {storage, scanner}
    result = {
        "database": database,
        "storage": storage,
        "scanner": scanner,
        "files_enabled": settings.storage_enabled,
    }
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"success": True, "message": None, "data": result}
        if healthy
        else {"detail": result},
        headers={"Cache-Control": "no-store"},
    )
