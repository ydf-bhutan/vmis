from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.integrations.object_storage import get_object_storage
from app.integrations.object_storage.exceptions import ObjectStorageError

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live():
    return {"success": True, "message": None, "data": {"status": "alive"}}


@router.get("/ready")
async def ready(
    db: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)
):
    database = "healthy"
    storage = "disabled"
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
    healthy = database == "healthy" and storage != "unavailable"
    result = {
        "database": database,
        "storage": storage,
        "files_enabled": settings.storage_enabled,
    }
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"success": True, "message": None, "data": result}
        if healthy
        else {"detail": result},
        headers={"Cache-Control": "no-store"},
    )
