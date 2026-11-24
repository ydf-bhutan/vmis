"""Explicit, authenticated tools available to the Vimo agent."""

import asyncio
import json
import uuid

import httpx
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from langchain_core.tools import BaseTool, tool
from langgraph.config import get_stream_writer
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.guidance import embeddings, search
from app.modules.assistant.schemas import ProposedName
from app.modules.assistant.services import observability, user_tools
from app.modules.assistant.services.evidence import Evidence
from app.modules.permissions.services.authorization import has_permission


def create_user_tools(
    credentials: HTTPAuthorizationCredentials,
    settings: Settings,
    client: httpx.AsyncClient | None = None,
    evidence: Evidence | None = None,
) -> list[BaseTool]:
    proposal_lock = asyncio.Lock()
    proposal_created = False

    @tool
    async def find_users(query: str) -> str:
        """Find up to 10 permitted user accounts by name or username; use to identify a user before preparing a name change."""
        try:
            async with get_session_factory()() as db:
                actor = await user_tools.actor_with_permissions(
                    db, credentials, settings, "users.read"
                )
                result = await user_tools.search_users(db, actor, query)
                if evidence is not None:
                    evidence.user_lookup = True
                    evidence.users.update(
                        uuid.UUID(user["id"]) for user in result["users"]
                    )
                return json.dumps(result, ensure_ascii=True)
        except HTTPException as exc:
            if exc.status_code == 401:
                return "Your session has expired. Sign in again."
            if exc.status_code == 422:
                return "Enter a search of 2 to 100 characters."
            return "You cannot access these users."

    @tool
    async def prepare_user_name_change(
        user_id: uuid.UUID,
        first_name: str,
        middle_name: str | None = None,
        last_name: str | None = None,
    ) -> str:
        """Prepare a name change for review. Omit middle_name and last_name when not provided; do not use text like 'None'."""
        nonlocal proposal_created
        try:
            # Some models serialize an absent optional argument as the literal
            # string "None" rather than JSON null or omitting the argument.
            middle_name = None if middle_name == "None" else middle_name
            last_name = None if last_name == "None" else last_name
            proposed = ProposedName(
                first_name=first_name, middle_name=middle_name, last_name=last_name
            )
            async with proposal_lock:
                if proposal_created:
                    return "A name change is already awaiting the user's review."
                async with get_session_factory()() as db:
                    actor = await user_tools.actor_with_permissions(
                        db,
                        credentials,
                        settings,
                        "users.read",
                        "users.update",
                        "roles.assign",
                    )
                    proposal = await user_tools.propose_name(
                        db, actor, user_id, proposed
                    )
                proposal_created = True
            if evidence is not None:
                evidence.users.add(user_id)
            get_stream_writer()({"type": "name_proposal", "proposal": proposal})
            return "A name change is awaiting the user's explicit confirmation. It has not been applied."
        except HTTPException as exc:
            if exc.status_code == 401:
                return "Your session has expired. Sign in again."
            if exc.status_code == 422:
                return "The proposed name is invalid or unchanged."
            return "This user could not be found or you cannot update them."
        except ValueError:
            return "The proposed name is invalid."

    @tool
    async def search_platform_guides(query: str) -> str:
        """Find reviewed VMIS instructions and approved links for using the platform, profile and account settings."""
        query = query.strip()
        if len(query) < 2 or len(query) > 250:
            return "Enter a platform question between 2 and 250 characters."
        try:
            # Authenticate before sending the question to the embedding service.
            async with get_session_factory()() as db:
                actor = await user_tools.actor_with_permissions(
                    db, credentials, settings
                )
                permissions = {
                    permission
                    for permission in search.PERMISSIONS
                    if await has_permission(db, actor.id, permission)
                }
            with observability.retrieval(
                query,
                semantic_requested=client is not None,
                parent_run_id=observability.tool_parent_run_id(),
            ) as span:
                vector = None
                if client is not None:
                    try:
                        vector = (
                            await embeddings.embed(
                                client, settings, [query], query=True
                            )
                        )[0]
                    except embeddings.EmbeddingUnavailable:
                        pass
                diagnostics: dict = {}
                guides = await search.search_guides(
                    client,
                    settings,
                    query,
                    permissions,
                    vector,
                    diagnostics=diagnostics,
                )
                async with get_session_factory()() as db:
                    actor = await user_tools.actor_with_permissions(
                        db, credentials, settings
                    )
                    current_permissions = {
                        permission
                        for permission in search.PERMISSIONS
                        if await has_permission(db, actor.id, permission)
                    }
                allowed_ids = {
                    guide.id
                    for guide in search.GUIDES
                    if search.allowed(guide, current_permissions)
                }
                guides = [guide for guide in guides if guide["id"] in allowed_ids]
                if evidence is not None:
                    returned_ids = {guide["id"] for guide in guides}
                    evidence.guides.update(
                        (guide.id, guide.version)
                        for guide in search.GUIDES
                        if guide.id in returned_ids
                    )
                for key in ("semantic_scores", "keyword_ranks"):
                    if key in diagnostics:
                        diagnostics[key] = {
                            k: v
                            for k, v in diagnostics[key].items()
                            if k in allowed_ids
                        }
                observability.update(
                    span,
                    output=guides,
                    metadata={**diagnostics, "embedding_available": vector is not None},
                )
            if not guides:
                return "No reviewed guide is available for this question. Ask for clarification or say you cannot find reliable instructions."
            return json.dumps({"guides": guides}, ensure_ascii=True)
        except HTTPException as exc:
            return (
                "Your session has expired. Sign in again."
                if exc.status_code == 401
                else "Platform guidance is unavailable for this account."
            )
        except SQLAlchemyError:
            return "Platform guidance is temporarily unavailable. Do not invent instructions."

    return [find_users, prepare_user_name_change, search_platform_guides]
