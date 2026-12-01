"""Save shortlist activity in the owner's Vimo transcript."""

from datetime import timedelta

from app.modules.assistant.services.conversations import append_shortlist_turn

from .intent import IntentRequest, ShortlistIntent
from .schemas import SelectionCriteria, SelectionSummary, ShortlistChatRef


def required_permissions(criteria: SelectionCriteria, ranking=()) -> list[str]:
    permissions = []
    if criteria.skill_id is not None:
        permissions.append("skills.read")
    if (
        criteria.min_hours is not None
        or criteria.max_hours is not None
        or criteria.min_events is not None
        or set(ranking) & {"verified_hours", "attended_events", "event_threshold"}
    ):
        permissions.append("hours.read")
    return permissions


async def save_interpretation(
    db,
    actor,
    shortlist_id,
    data: IntentRequest,
    result: ShortlistIntent,
    *,
    elapsed: timedelta = timedelta(),
):
    if data.history is None:
        return
    criteria = SelectionCriteria(
        **result.additional_criteria,
        skill_id=result.skill_id,
        min_hours=result.min_hours,
        max_hours=result.max_hours,
    )
    details: dict = {"kind": "criteria"}
    permissions = required_permissions(criteria, result.ranking)
    answer = result.reply or result.question
    if not answer:
        answer = (
            "You can review the matches before saving this selection."
            if result.review_requested
            else "The current shortlist requirements are shown below."
        )
    if result.outcome == "inform":
        details["kind"] = "note"
    elif result.outcome == "match":
        details["intent"] = result.model_dump(mode="json")
        details["labels"] = {
            **result.additional_labels,
            **({"skill_id": result.skill_name} if result.skill_name else {}),
            **({"min_hours": result.min_hours} if result.min_hours is not None else {}),
            **({"max_hours": result.max_hours} if result.max_hours is not None else {}),
        }
    else:
        if result.hours_to_clarify:
            permissions.append("hours.read")
        if result.skill_options or result.choose_catalog_skill:
            permissions.append("skills.read")
        details["clarification"] = {
            "request": data.request,
            "amount": result.hours_to_clarify,
            "skills": [
                option.model_dump(mode="json") for option in result.skill_options
            ],
            "chooseCatalogSkill": result.choose_catalog_skill,
            "answers": data.model_dump(
                mode="json", include={"hours_bound", "skill_choice"}, exclude_none=True
            ),
            "question": result.question,
        }
    await append_shortlist_turn(
        db,
        actor.user_id,
        data.history,
        shortlist_id,
        prompt=data.reply_text or data.request,
        answer=answer,
        details=details,
        permissions=permissions,
        organization_id=criteria.organization_id,
        hide_prompt=data.hide_history_prompt,
        elapsed=elapsed,
    )
    await db.commit()


async def save_confirmation(
    db,
    actor,
    shortlist_id,
    ref: ShortlistChatRef | None,
    run: SelectionSummary,
    criteria: SelectionCriteria,
    ranking=(),
) -> SelectionSummary:
    if ref is not None:
        await append_shortlist_turn(
            db,
            actor.user_id,
            ref,
            shortlist_id,
            prompt="Run selection",
            answer="Selection saved.",
            details={"kind": "selection", "run": run.model_dump(mode="json")},
            permissions=required_permissions(criteria, ranking),
            organization_id=criteria.organization_id,
        )
    return run
