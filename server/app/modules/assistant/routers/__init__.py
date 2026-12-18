"""All Vimo HTTP routes, mounted once by the application."""

from fastapi import APIRouter

from app.modules.assistant.routers import actions, chat, conversations, settings

router = APIRouter()
for module in (settings, chat, conversations, actions):
    router.include_router(module.router)
