import uuid
from typing import cast

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import case, func, or_, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db, get_session_factory
from app.modules.assistant.credentials import decrypt_key
from app.modules.assistant.models import (
    AssistantChatRateLimit,
    AssistantCredential,
    AssistantSettings,
)
from app.modules.assistant.providers import (
    ProviderError,
    resolve_provider,
)
from app.modules.assistant.schemas import (
    AssistantSettingsRead,
    AssistantSettingsUpdate,
    ChatRequest,
    Provider,
)
from app.modules.assistant.services import settings as settings_service
from app.modules.assistant.services import user_tools
from app.modules.assistant.services.streaming import stream_events
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.permissions.services.authorization import (
    get_current_user,
    require_permission,
)
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1", tags=["Vimo assistant"])


@router.post("/assistant/name-proposals/{proposal_id}/approve")
async def approve_name_proposal(
    proposal_id: uuid.UUID,
    actor: User = Depends(require_permission("users.update")),
    _: User = Depends(require_permission("roles.assign")),
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse(data=await user_tools.decide_name(db, actor, proposal_id, True))


@router.post("/assistant/name-proposals/{proposal_id}/reject")
async def reject_name_proposal(
    proposal_id: uuid.UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse(data=await user_tools.decide_name(db, actor, proposal_id, False))


@router.get(
    "/admin/assistant-settings", response_model=ApiResponse[AssistantSettingsRead]
)
async def read_settings(
    actor: WorkflowActor = Depends(require_actor_permission("assistant.settings.read")),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return await settings_service.read_settings(db, settings)


@router.put(
    "/admin/assistant-settings", response_model=ApiResponse[AssistantSettingsRead]
)
async def update_settings(
    data: AssistantSettingsUpdate,
    actor: WorkflowActor = Depends(
        require_actor_permission("assistant.settings.update")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return await settings_service.update_settings(data, actor, db, settings)


def _bearer_credentials(request: Request) -> HTTPAuthorizationCredentials:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Missing bearer token")
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


@router.post("/assistant/chat/stream", dependencies=[Depends(_bearer_credentials)])
async def chat(request: Request, data: ChatRequest):
    # Close the authentication/settings session before opening a long-lived stream.
    credentials = _bearer_credentials(request)
    settings = get_settings()
    async with get_session_factory()() as db:
        user = await get_current_user(credentials, db, settings)
        user_id = user.id
        row = await db.get(AssistantSettings, 1)
        if not row or not row.enabled:
            raise HTTPException(
                503, "Vimo is not configured. Contact an administrator."
            )
        try:
            credential = await db.get(AssistantCredential, row.provider)
            saved_key = (
                decrypt_key(settings, row.provider, credential.ciphertext)
                if credential
                else None
            )
            config = resolve_provider(
                settings, cast(Provider, row.provider), row.model, saved_key
            )
            settings_version = row.version
        except ProviderError as exc:
            raise HTTPException(503, str(exc)) from None
        expired = AssistantChatRateLimit.window_started_at <= func.now() - text(
            "INTERVAL '1 minute'"
        )
        allowed = await db.scalar(
            insert(AssistantChatRateLimit)
            .values(user_id=user_id, window_started_at=func.now(), request_count=1)
            .on_conflict_do_update(
                index_elements=[AssistantChatRateLimit.user_id],
                set_={
                    "window_started_at": case(
                        (expired, func.now()),
                        else_=AssistantChatRateLimit.window_started_at,
                    ),
                    "request_count": case(
                        (expired, 1), else_=AssistantChatRateLimit.request_count + 1
                    ),
                },
                where=or_(
                    expired,
                    AssistantChatRateLimit.request_count
                    < settings.vimo_chat_requests_per_minute,
                ),
            )
            .returning(AssistantChatRateLimit.request_count)
        )
        if allowed is None:
            raise HTTPException(429, "Too many requests. Please try again shortly.")
        await db.commit()

    return StreamingResponse(
        stream_events(
            request, data, settings, credentials, config, user_id, settings_version
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
