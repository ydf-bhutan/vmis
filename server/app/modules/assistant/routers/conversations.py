"""Owner-only conversation history: list, read, rename and delete."""

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.assistant.schemas.assistant import (
    ConversationPage,
    ConversationRename,
    TurnPage,
)
from app.modules.assistant.services import conversations
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1", tags=["Vimo assistant"])


@router.get("/assistant/conversations", response_model=ApiResponse[ConversationPage])
async def list_conversations(
    response: Response,
    limit: int = Query(25, ge=1, le=50),
    cursor: str | None = Query(None, max_length=160),
    search: str = Query("", max_length=120),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await conversations.list_conversations(db, actor.id, limit, cursor, search)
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


@router.patch("/assistant/conversations/{conversation_id}", status_code=204)
async def rename_conversation(
    conversation_id: uuid.UUID,
    data: ConversationRename,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await conversations.rename_conversation(db, actor.id, conversation_id, data.title)
    return Response(status_code=204)


@router.delete("/assistant/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: uuid.UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await conversations.delete_conversation(db, actor.id, conversation_id)
    return Response(status_code=204)
