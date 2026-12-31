"""Combine the Knowledge Base endpoints."""

from fastapi import APIRouter

from app.modules.knowledge.routers.documents import router as documents_router

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])
router.include_router(documents_router)

__all__ = ["router"]
