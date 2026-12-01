"""Draft a Y-VIA overview from authorized, aggregate period evidence."""

import asyncio
import json
import logging
from contextlib import aclosing
from uuid import UUID

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field

from app.modules.assistant.providers import ProviderError, ThinkingDelta, stream_text
from app.modules.assistant.schemas import ChatMessage
from app.modules.assistant.services import admission
from app.modules.assistant.services.capability_access import (
    Capability,
    require_capability,
)
from app.modules.assistant.services.provider_access import (
    active_provider,
    consume_request,
)
from app.modules.assistant.services.runtime import AssistantRuntime
from app.modules.assistant.services.spending import budget_scope
from app.modules.assistant.services.usage import admitted_operation
from app.modules.onboarding.services.common import get_actor
from app.modules.permissions.services.authorization import get_current_user
from app.modules.reports.yvia_period import PeriodEvidence, PeriodKey, read_period
from app.modules.users.models import User


class DraftOverview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    overview: str = Field(
        min_length=1, max_length=1200, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$"
    )


_slots = asyncio.Semaphore(2)
logger = logging.getLogger("uvicorn.error")


def overview_facts(key: PeriodKey, evidence: PeriodEvidence) -> dict:
    return {
        "period": [key.date_from.isoformat(), key.date_to.isoformat()],
        "submitted_activity_reports": len(evidence.activities),
        "completed_activities_without_submitted_reports": evidence.missing_reports,
        "verified_attendance_records_from_submitted_activities": sum(
            activity.total for activity in evidence.activities
        ),
        "shared_activities_included_in_attendance": sum(
            activity.shared for activity in evidence.activities
        ),
        "submitted_reports_missing_outcomes": sum(
            not activity.outcomes for activity in evidence.activities
        ),
        "submitted_reports_missing_annexes": sum(
            not activity.annexes for activity in evidence.activities
        ),
        "new_volunteer_affiliations": evidence.new_volunteers,
        "new_coordinator_assignments": evidence.new_coordinators,
    }


async def draft_overview(
    db,
    actor,
    key: PeriodKey,
    report_id: UUID | None,
    settings,
    runtime: AssistantRuntime,
    credentials: HTTPAuthorizationCredentials | None,
    request_id: UUID | None = None,
) -> DraftOverview:
    await require_capability(db, Capability.REPORTING, actor.permissions)
    report = await read_period(db, actor, key, report_id)
    if "save" not in report.actions:
        raise HTTPException(
            403, "You can draft an overview only for a report you can edit."
        )
    if not report.evidence.activities:
        raise HTTPException(
            422, "At least one submitted event report is needed to draft an overview."
        )
    config, _ = await active_provider(db, settings)
    await consume_request(db, settings, actor.user_id)
    await db.commit()
    if _slots.locked():
        logger.info("vimo_provider_worker_busy operation=yvia_overview")
        raise HTTPException(503, "Vimo is busy. Try again shortly.")
    facts = overview_facts(key, report.evidence)
    try:
        async with (
            _slots,
            admission.provider_slot(
                runtime.redis, settings, actor.user_id, "yvia_overview"
            ),
            admitted_operation(
                db,
                settings,
                actor.user_id,
                "yvia_overview",
                request_id,
                {**key.model_dump(mode="json"), "report_id": report_id},
            ),
            asyncio.timeout(30),
        ):
            parts: list[str] = []
            size = 0
            with budget_scope(settings):
                async with aclosing(
                    stream_text(
                        config,
                        [ChatMessage(role="user", content=json.dumps(facts))],
                        runtime.http,
                        system=(
                            "Draft a concise Y-VIA progress overview from the supplied facts. "
                            "Return a JSON object with only an overview string, in up to three sentences. "
                            "Use the provided values only. Describe attendance as attendance records, since participants can repeat. "
                            "Mention shared activities if their counts affect the interpretation. "
                            "Do not infer impacts, reasons, trends, targets, or any other information."
                        ),
                        json_schema=DraftOverview.model_json_schema(),
                    )
                ) as stream:
                    async for part in stream:
                        if isinstance(part, ThinkingDelta):
                            continue
                        size += len(part)
                        if size > 4096:
                            raise ValueError("Response is too long.")
                        parts.append(part)
            raw = "".join(parts).strip()
            if raw.startswith("```") and raw.endswith("```"):
                raw = raw.split("\n", 1)[-1].removesuffix("```").strip()
            draft = DraftOverview.model_validate_json(raw)
    except (ProviderError, TimeoutError, ValueError) as exc:
        logger.info(
            "vimo_provider_error operation=yvia_overview reason=%s", type(exc).__name__
        )
        raise HTTPException(
            503, "Vimo could not draft the overview. Try again shortly."
        ) from None
    # Rebuild the actor after the provider call so both grants and assignments are current.
    cached_user = await db.get(User, actor.user_id)
    if cached_user is not None:
        db.expire(cached_user)
    user = await get_current_user(credentials, db, settings)
    current_actor = await get_actor(user, db)
    await require_capability(db, Capability.REPORTING, current_actor.permissions)
    current = await read_period(db, current_actor, key, report_id)
    if "save" not in current.actions or current.version != report.version:
        raise HTTPException(
            409, "The report changed while Vimo was drafting. Reload and try again."
        )
    return draft
