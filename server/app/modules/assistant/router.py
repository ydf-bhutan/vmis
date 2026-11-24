import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db, get_session_factory
from app.modules.assistant.schemas import (
    AssistantSettingsRead,
    AssistantSettingsUpdate,
    ChatRequest,
    ConversationPage,
    PersistentChatRequest,
    TurnPage,
)
from app.modules.assistant.services import conversations, user_tools
from app.modules.assistant.services import settings as settings_service
from app.modules.assistant.services.provider_access import (
    active_provider,
    consume_request,
)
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
async def chat(request: Request, data: ChatRequest | PersistentChatRequest):
    # Close the authentication/settings session before opening a long-lived stream.
    credentials = _bearer_credentials(request)
    settings = get_settings()
    async with get_session_factory()() as db:
        user = await get_current_user(credentials, db, settings)
        user_id = user.id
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


@router.get("/assistant/conversations", response_model=ApiResponse[ConversationPage])
async def list_conversations(
    response: Response,
    limit: int = Query(25, ge=1, le=50),
    cursor: str | None = Query(None, max_length=160),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await conversations.list_conversations(db, actor.id, limit, cursor)
    )


@router.get(
    "/assistant/conversations/{conversation_id}/turns",
    response_model=ApiResponse[TurnPage],
)
async def read_turns(
    conversation_id: uuid.UUID,
    response: Response,
    limit: int = Query(20, ge=1, le=30),
    before: int | None = Query(None, ge=1, le=2147483647),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await conversations.read_turns(db, actor, conversation_id, limit, before)
    )


@router.delete("/assistant/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: uuid.UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await conversations.delete_conversation(db, actor.id, conversation_id)
    return Response(status_code=204)
