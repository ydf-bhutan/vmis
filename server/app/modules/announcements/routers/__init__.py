from fastapi import APIRouter

from app.modules.announcements.routers.announcements import (
    router as announcements_router,
)
from app.modules.announcements.routers.attachments import router as attachments_router

router = APIRouter()
# Fixed paths come before /{id} paths, so order matters here.
for child in (
    announcements_router,
    attachments_router,
):
    router.include_router(child)

__all__ = ["router"]
