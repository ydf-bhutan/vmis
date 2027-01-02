"""The streamed chat endpoint. Authentication runs before the long-lived stream."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.modules.assistant.schemas.assistant import ChatRequest, PersistentChatRequest
from app.modules.assistant.services.capability_access import may_use_vimo
from app.modules.assistant.services.provider_access import (
    active_provider,
    consume_request,
)
from app.modules.assistant.services.streaming import stream_events
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.permissions.services.authorization import get_current_user

router = APIRouter(prefix="/api/v1", tags=["Vimo assistant"])


def _bearer_credentials(request: Request) -> HTTPAuthorizationCredentials:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Missing bearer token")
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


@router.post("/assistant/chat/stream", dependencies=[Depends(_bearer_credentials)])
async def chat(request: Request, data: ChatRequest | PersistentChatRequest):
    # Close the authentication/settings session before opening a long-lived stream.
    credentials = _bearer_credentials(request)
    settings = get_settings()
    async with get_session_factory()() as db:
        user = await get_current_user(credentials, db, settings, request=request)
        user_id = user.id
        # Refuse before the provider is chosen or the person's usage is counted.
        if not may_use_vimo(await get_user_permission_codes(db, user_id)):
            raise HTTPException(403, "Vimo is not available for your account.")
        config, settings_version = await active_provider(db, settings)
        await consume_request(db, settings, user_id)
        await db.commit()

    return StreamingResponse(
        stream_events(
            request, data, settings, credentials, config, user_id, settings_version
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
