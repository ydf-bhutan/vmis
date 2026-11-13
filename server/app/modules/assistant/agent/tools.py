"""Explicit, authenticated tools available to the Vimo agent."""

import asyncio
import json
import uuid

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from langchain_core.tools import BaseTool, tool
from langgraph.config import get_stream_writer

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.schemas import ProposedName
from app.modules.assistant.services import user_tools


def create_user_tools(
    credentials: HTTPAuthorizationCredentials, settings: Settings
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

    return [find_users, prepare_user_name_change]
