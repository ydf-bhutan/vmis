from fastapi import APIRouter

from app.modules.organizations.routers import (
    admin,
    certificates,
    logos,
    memberships,
    public,
    requests,
)

router = APIRouter()
for child in (public.router, admin.router, requests.router, memberships.router):
    router.include_router(child)
router.include_router(logos.router)
router.include_router(certificates.router)
