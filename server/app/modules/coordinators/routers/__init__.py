from fastapi import APIRouter

from app.modules.coordinators.routers import applications, assignments

router = APIRouter()
router.include_router(applications.router)
router.include_router(assignments.router)
