"""Draft a Y-VIA overview from authorized, aggregate period evidence."""

import asyncio
import json
from contextlib import aclosing

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.modules.assistant.providers import ProviderError, ThinkingDelta, stream_text
from app.modules.assistant.schemas import ChatMessage
from app.modules.assistant.services.provider_access import (
    active_provider,
    consume_request,
)
from app.modules.reports.yvia_period import PeriodEvidence, PeriodKey, read_period


class DraftOverview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    overview: str = Field(
        min_length=1, max_length=1200, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$"
    )


_slots = asyncio.Semaphore(2)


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


async def draft_overview(db, actor, key: PeriodKey, settings, http) -> DraftOverview:
    report = await read_period(db, actor, key)
    if "save" not in report.actions:
        raise HTTPException(
            403, "You can draft an overview only for a report you can edit."
        )
    if not report.evidence.activities:
        raise HTTPException(
            422, "At least one submitted event report is needed to draft an overview."
        )
    if _slots.locked():
        raise HTTPException(503, "Vimo is busy. Try again shortly.")
    config, _ = await active_provider(db, settings)
    await consume_request(db, settings, actor.user_id)
    await db.commit()
    facts = overview_facts(key, report.evidence)
    try:
        async with _slots, asyncio.timeout(30):
            parts: list[str] = []
            size = 0
            async with aclosing(
                stream_text(
                    config,
                    [ChatMessage(role="user", content=json.dumps(facts))],
                    http,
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
    except (ProviderError, TimeoutError, ValueError):
        raise HTTPException(
            503, "Vimo could not draft the overview. Try again shortly."
        ) from None
    # The provider can take time. Recheck the reporting scope before returning its output.
    current = await read_period(db, actor, key)
    if "save" not in current.actions or current.version != report.version:
        raise HTTPException(
            409, "The report changed while Vimo was drafting. Reload and try again."
        )
    return draft
