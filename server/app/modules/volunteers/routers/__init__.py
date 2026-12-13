from fastapi import APIRouter

from app.modules.volunteers.routers import applications, directory, own, review

router = APIRouter()
router.include_router(own.router)
router.include_router(review.router)
router.include_router(directory.router)
router.include_router(applications.router)
