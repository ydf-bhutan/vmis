from fastapi import APIRouter

from app.modules.events.routers.attendance import router as attendance_router
from app.modules.events.routers.certificate_requests import (
    router as certificate_requests_router,
)
from app.modules.events.routers.certificate_templates import (
    router as certificate_templates_router,
)
from app.modules.events.routers.certificates import router as certificates_router
from app.modules.events.routers.events import router as events_router
from app.modules.events.routers.feedback import router as feedback_router
from app.modules.events.routers.lifecycle import router as lifecycle_router
from app.modules.events.routers.opportunities import router as opportunities_router
from app.modules.events.routers.participants import router as participants_router
from app.modules.events.routers.reports import router as reports_router
from app.modules.events.routers.settings import router as settings_router

router = APIRouter()
# Fixed paths come before /{id} paths, so order matters here.
for child in (
    certificate_templates_router,
    certificates_router,
    certificate_requests_router,
    feedback_router,
    opportunities_router,
    participants_router,
    attendance_router,
    reports_router,
    settings_router,
    events_router,
    lifecycle_router,
):
    router.include_router(child)

__all__ = ["router"]
