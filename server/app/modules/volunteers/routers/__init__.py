from fastapi import APIRouter

from app.modules.volunteers.routers import directory, own, review

router = APIRouter()
router.include_router(own.router)
router.include_router(review.router)
router.include_router(directory.router)
