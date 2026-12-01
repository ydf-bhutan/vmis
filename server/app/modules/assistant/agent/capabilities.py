"""Route volunteer selection into the authorized shortlisting workflow."""

import re

from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.services.capability_access import (
    Capability,
    capability_available,
)
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.permissions.services.authorization import get_current_user

_SHORTLIST = re.compile(
    r"\bshortlist(?:ing)?\b"
    r"|\b(?:pick|select|choose|draw|recruit)\b.{0,80}\bvolunteers?\b"
    r"|\b(?:find|show|give|list|need|want|looking for)\b.{0,50}\bvolunteers?\s+(?:with|who|having|aged|from)\b",
    re.IGNORECASE,
)
_GUIDANCE = re.compile(
    r"\b(?:how\s+(?:do i|can i|should i|to)|where\s+(?:do i|can i|is)|what\s+is)\b"
    r"|^\s*(?:please\s+)?explain\b",
    re.IGNORECASE,
)
_REPORTING = re.compile(
    r"\b(?:attended|attendance|participation|reports?|registered last|registered this)\b",
    re.IGNORECASE,
)
_EXPLICIT_SELECTION = re.compile(
    r"\b(?:shortlist(?:ing)?|pick|select|choose|draw|recruit)\b", re.IGNORECASE
)
_MANAGE_SHORTLIST = re.compile(
    r"\b(?:delete|rename|archive|restore)\s+"
    r"(?:(?:my|our|the|this|that|an?|existing|volunteer)\s+)*shortlist\b",
    re.IGNORECASE,
)
SHORTLIST_READY = "Choose or create a volunteer shortlist to continue."
SHORTLIST_FORBIDDEN = "You don't have access to volunteer shortlisting."
SHORTLIST_PERMISSIONS = frozenset({"volunteers.read_all", "volunteers.read_scoped"})


def is_guidance_request(prompt: str) -> bool:
    return bool(_GUIDANCE.search(prompt))


def is_shortlisting_request(prompt: str) -> bool:
    """Keep explicit selection criteria on the VMIS side before model routing."""
    selection_prompt = _MANAGE_SHORTLIST.sub("", prompt)
    return (
        not is_guidance_request(prompt)
        and bool(_SHORTLIST.search(selection_prompt))
        and (
            not _REPORTING.search(prompt)
            or bool(_EXPLICIT_SELECTION.search(selection_prompt))
        )
    )


async def can_shortlist(
    credentials: HTTPAuthorizationCredentials, settings: Settings
) -> bool:
    async with get_session_factory()() as db:
        actor = await get_current_user(credentials, db, settings)
        permissions = await get_user_permission_codes(db, actor.id)
        return bool(SHORTLIST_PERMISSIONS.intersection(permissions)) and (
            await capability_available(db, Capability.SHORTLISTING, permissions)
        )
