"""Extract shortlist criteria using a local model with no VMIS data access."""

import asyncio
import json
import re
from contextlib import aclosing
from typing import Annotated, Literal

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.providers import (
    ProviderConfig,
    ProviderError,
    ThinkingDelta,
    stream_text,
)
from app.modules.assistant.schemas import ChatMessage
from app.modules.skills.models import Skill

from .schemas import AssignmentType, ShortlistKind

HourValue = Annotated[str, Field(pattern=r"^\d{1,7}(\.\d{1,2})?$")]
_model_slots = asyncio.Semaphore(2)


class IntentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request: str = Field(min_length=1, max_length=300)


class ShortlistIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    outcome: Literal["match", "clarify", "unsupported"]
    assignment_type: AssignmentType | None = None
    skill_name: str | None = Field(default=None, min_length=1, max_length=100)
    min_hours: HourValue | None = None
    max_hours: HourValue | None = None


# Only fixed vocabulary, catalog-skill placeholders, and explicit hour values
# can leave VMIS. Unknown portions reject the entire request.
_WORDS = frozenset(
    ["a", "about", "aid", "all", "among", "an", "and", "anyone", "are", "as", "at", "between", "can", "could", "cluster", "coordinator", "coordinators", "coordination", "did", "do", "does", "dzongkhag", "find", "for", "from", "give", "had", "has", "have", "having", "help", "hour", "hours", "i", "in", "is", "knows", "know", "least", "less", "list", "logged", "looking", "max", "maximum", "me", "min", "minimum", "more", "most", "need", "no", "of", "only", "or", "our", "participation", "people", "please", "put", "qualified", "recorded", "search", "service", "show", "skill", "skills", "someone", "than", "that", "the", "them", "to", "trained", "up", "verified", "volunteer", "volunteers", "volunteering", "want", "was", "what", "which", "who", "with", "work", "worked", "would"]
)
_AMOUNT = r"[0-9]{1,7}(?:\.[0-9]{1,2})?"
_HOUR_VALUE = re.compile(
    rf"(?<![\w.])({_AMOUNT})(?=\s+(?:(?:or more|or less|verified|service|participation|coordinator|volunteering)\s+)*hours?\b)"
    rf"|(?<=between )({_AMOUNT})(?= and {_AMOUNT} hours?\b)"
)


async def provider_criteria(
    db: AsyncSession, request: str, permissions: frozenset[str]
):
    # Compare word sequences locally so no raw search term goes to a provider.
    if not re.fullmatch(r"[\w\s.,?!&'()/+-]+", request):
        raise HTTPException(
            422, "Use shortlist criteria only. Leave out names and contact details."
        )
    text = " ".join(request.lower().split()).rstrip(".?!")
    if re.search(r"\b(?:hourvalue|catalogskill)\b", text):
        raise HTTPException(422, "Use shortlist criteria only.")
    words = list(re.finditer(r"[\w&'()/+-]+", text))
    if len(words) > 35:
        raise HTTPException(422, "Use a shorter shortlist request.")
    spans = {
        text[words[start].start() : words[end].end()]: (
            words[start].start(),
            words[end].end(),
        )
        for start in range(len(words))
        for end in range(start, min(start + 6, len(words)))
    }
    skills = (
        list(
            await db.scalars(
                select(Skill.name).where(
                    Skill.is_active.is_(True), func.lower(Skill.name).in_(spans)
                )
            )
        )
        if spans
        else []
    )
    # Prefer the longest catalog name when two matches describe the same phrase.
    skills.sort(key=len, reverse=True)
    matches: list[tuple[int, int, str]] = []
    for name in skills:
        start, end = spans[name.lower()]
        if all(end <= left or start >= right for left, right, _ in matches):
            matches.append((start, end, name))
    if len(matches) > 1:
        raise HTTPException(422, "Search for one verified skill at a time.")
    skill_name = None
    if matches:
        if "skills.read" not in permissions:
            raise HTTPException(403, "You do not have access to the skill catalog.")
        start, end, skill_name = matches[0]
        text = f"{text[:start]} catalogskill {text[end:]}"
    values = [match[0] for match in _HOUR_VALUE.finditer(text)]
    rest = _HOUR_VALUE.sub(" hourvalue ", text)
    if values and "hours.read" not in permissions:
        raise HTTPException(403, "You do not have access to verified hours.")
    tokens = re.findall(r"[a-z]+", rest)
    if (
        not tokens
        or not re.fullmatch(r"[a-z\s,?.!]+", rest)
        or any(token not in _WORDS | {"hourvalue", "catalogskill"} for token in tokens)
        or any(float(value) > 1_000_000 for value in values)
    ):
        raise HTTPException(
            422,
            "I can send verified skills, hours and appointment criteria only. Remove personal details or use the manual filters.",
        )
    # Rebuild from validated tokens. Numeric values are canonicalized and never
    # exported unless explicitly attached to an hours unit.
    amounts = iter(values)
    return " ".join(
        next(amounts) if token == "hourvalue" else token for token in tokens
    ), skill_name


async def interpret(
    config: ProviderConfig,
    client: httpx.AsyncClient,
    criteria: str,
    skill_name: str | None,
    kind: ShortlistKind,
    permissions: frozenset[str],
) -> ShortlistIntent:
    if _model_slots.locked():
        raise HTTPException(503, "Vimo is busy. Try again shortly.")
    hours = (
        "verified coordinator hours"
        if kind == "coordinator"
        else "verified participation hours"
    )
    system = (
        f"Read these criteria for a {kind} shortlist and return only a JSON object. "
        f"Hours mean {hours}. Use inclusive min_hours and max_hours as decimal strings. "
        "A catalogskill marker is already resolved; never output a skill_name. "
        "Cluster means ORGANIZATION and dzongkhag means ADMINISTRATIVE_AREA for coordinator lists. "
        "Use clarify when the criteria are vague, unsupported when any condition cannot be represented. "
        "Never invent or drop criteria. Return only JSON matching this schema: "
        + json.dumps(ShortlistIntent.model_json_schema())
    )
    try:
        async with _model_slots, asyncio.timeout(35):
            parts = []
            size = 0
            async with aclosing(
                stream_text(
                    config,
                    [ChatMessage(role="user", content=criteria)],
                    client,
                    system=system,
                )
            ) as stream:
                async for part in stream:
                    if isinstance(part, ThinkingDelta):
                        continue
                    size += len(part)
                    if size > 4096:
                        raise ValueError("Oversized provider response")
                    parts.append(part)
            raw = "".join(parts).strip()
            if raw.startswith("```") and raw.endswith("```"):
                raw = raw.split("\n", 1)[-1].removesuffix("```").strip()
            intent = ShortlistIntent.model_validate_json(raw)
    except (ProviderError, TimeoutError, ValueError):
        raise HTTPException(
            503, "Vimo could not interpret the search. Try again."
        ) from None

    if intent.outcome != "match":
        return ShortlistIntent(outcome=intent.outcome)
    if intent.assignment_type and kind != "coordinator":
        return ShortlistIntent(outcome="unsupported")
    if (
        intent.min_hours is not None or intent.max_hours is not None
    ) and "hours.read" not in permissions:
        raise HTTPException(403, "You do not have access to verified hours")
    minimum = float(intent.min_hours or 0)
    maximum = float(intent.max_hours or 1_000_000)
    if minimum > maximum or maximum > 1_000_000:
        return ShortlistIntent(outcome="clarify")
    requested_amounts = {
        float(value) for value in re.findall(rf"(?<!\w){_AMOUNT}(?!\w)", criteria)
    }
    interpreted_amounts = {
        float(value)
        for value in (intent.min_hours, intent.max_hours)
        if value is not None
    }
    if requested_amounts != interpreted_amounts:
        return ShortlistIntent(outcome="clarify")
    if not any(
        (intent.assignment_type, skill_name, intent.min_hours, intent.max_hours)
    ):
        return ShortlistIntent(outcome="clarify")
    return intent.model_copy(update={"skill_name": skill_name})
