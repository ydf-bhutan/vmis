"""Save shortlist activity in the owner's Vimo transcript."""

from app.modules.assistant.services.conversations import append_shortlist_turn

from .intent import IntentRequest, ShortlistIntent
from .schemas import SelectionCriteria, SelectionSummary, ShortlistChatRef


def required_permissions(criteria: SelectionCriteria) -> list[str]:
    permissions = []
    if criteria.skill_id is not None:
        permissions.append("skills.read")
    if criteria.min_hours is not None or criteria.max_hours is not None:
        permissions.append("hours.read")
    return permissions


async def save_interpretation(
    db, actor, shortlist_id, data: IntentRequest, result: ShortlistIntent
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
    permissions = required_permissions(criteria)
    answer = result.question or "Shortlist criteria updated."
    if result.outcome == "match":
        details["intent"] = result.model_dump(mode="json")
        details["labels"] = {
            **result.additional_labels,
            **({"skill_id": result.skill_name} if result.skill_name else {}),
            **({"min_hours": result.min_hours} if result.min_hours is not None else {}),
            **({"max_hours": result.max_hours} if result.max_hours is not None else {}),
        }
        if (
            not result.question
            and result.method == "draw"
            and result.capacity is not None
        ):
            answer = (
                f"Shortlist criteria updated. Random draw for {result.capacity} places."
            )
        elif not result.question and result.method == "all":
            answer = "Shortlist criteria updated. Select all eligible volunteers."
    elif result.hours_to_clarify or result.skill_options or result.choose_catalog_skill:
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
    )
    await db.commit()


async def save_confirmation(
    db,
    actor,
    shortlist_id,
    ref: ShortlistChatRef | None,
    run: SelectionSummary,
    criteria: SelectionCriteria,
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
            permissions=required_permissions(criteria),
            organization_id=criteria.organization_id,
        )
    return run
