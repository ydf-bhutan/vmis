"""Combine the Knowledge Base endpoints."""

from fastapi import APIRouter

from app.modules.knowledge.routers.documents import router as documents_router
from app.modules.knowledge.routers.guides import router as guides_router
from app.modules.knowledge.routers.search import router as search_router

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])
router.include_router(documents_router)
router.include_router(guides_router)
router.include_router(search_router)

__all__ = ["router"]
