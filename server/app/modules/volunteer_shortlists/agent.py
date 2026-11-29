"""Orchestrate a shortlist turn without exposing draft or roster data to tracing."""

import uuid
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.assistant.services import admission, observability
from app.modules.assistant.services.provider_access import active_provider
from app.modules.assistant.services.runtime import AssistantRuntime
from app.modules.assistant.services.spending import budget_scope
from app.modules.assistant.services.usage import admitted_operation
from app.modules.onboarding.services.common import WorkflowActor

from . import selection
from .intent import (
    CriteriaDraft,
    IntentRequest,
    ProposedIntent,
    ShortlistIntent,
    clarify,
    interpret,
    private_request,
    resolve_proposal,
    unsupported,
)
from .schemas import SelectionCriteria, ShortlistKind


class Turn(TypedDict, total=False):
    request: IntentRequest
    prior: CriteriaDraft | None
    proposal: ProposedIntent
    result: ShortlistIntent


@dataclass(frozen=True)
class Context:
    db: AsyncSession
    actor: WorkflowActor
    kind: ShortlistKind
    settings: Settings
    assistant: AssistantRuntime
    shortlist_id: uuid.UUID | None = None


async def propose(state: Turn, runtime: Runtime[Context]) -> Turn:
    ctx = runtime.context
    request = state["request"]
    if private_request(request.request):
        return {
            "result": unsupported(
                "Use eligibility criteria only. Leave out personal names, dates of birth, IDs and contact details."
            )
        }
    config, _ = await active_provider(ctx.db, ctx.settings)
    await ctx.db.commit()
    with observability.shortlist_step(
        "interpret-shortlist-criteria",
        "generation",
        model=config.model,
        metadata={"provider": config.provider},
    ) as span:
        usage: dict[str, int] = {}
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(
                admission.provider_slot(
                    ctx.assistant.redis,
                    ctx.settings,
                    ctx.actor.user_id,
                    "shortlist_interpretation",
                )
            )
            if ctx.shortlist_id is not None:
                payload = request.model_dump(mode="json", exclude={"request_id"})
                payload.update(shortlist_id=str(ctx.shortlist_id), kind=ctx.kind)
                await stack.enter_async_context(
                    admitted_operation(
                        ctx.db,
                        ctx.settings,
                        ctx.actor.user_id,
                        "shortlist_interpretation",
                        request.request_id
                        or (request.history.turn_id if request.history else None),
                        payload,
                    )
                )
                stack.enter_context(budget_scope(ctx.settings))
            proposal = await interpret(
                config,
                ctx.assistant.http,
                request.request,
                ctx.kind,
                state.get("prior"),
                on_usage=usage.update,
            )
        observability.update(
            span, output={"outcome": proposal.outcome}, usage_details=usage or None
        )
    return {"proposal": proposal}


async def resolve(state: Turn, runtime: Runtime[Context]) -> Turn:
    ctx = runtime.context
    request = state["request"]
    proposal = state["proposal"]
    with observability.shortlist_step("resolve-shortlist-criteria", "tool") as span:
        result = await resolve_proposal(
            ctx.db,
            request,
            proposal,
            ctx.kind,
            ctx.actor.permissions,
            ctx.actor.user_id,
        )
        observability.update(span, output={"outcome": result.outcome})
    if result.outcome != "match":
        return {"result": result}

    prior = state.get("prior")
    action = proposal.action
    has_changes = bool(
        result.additional_criteria
        or proposal.remove
        or result.skill_id
        or result.assignment_type
        or result.method
        or result.min_hours is not None
        or result.max_hours is not None
    )
    if action in {"show", "review"}:
        if has_changes:
            return {
                "result": clarify(
                    "Do you want to change the criteria or review the current draft?"
                )
            }
        if not request.conversational or ctx.kind != "volunteer" or not prior:
            return {
                "result": clarify(
                    "Describe who should qualify before reviewing a selection."
                )
            }
        if action == "review" and request.unresolved_followup:
            return {
                "result": clarify(
                    "The last change still needs clarification. Restate it or ask to show the current criteria."
                )
            }
        result.review_requested = action == "review"
        if action == "show":
            result.question = "Here are your current criteria."
    elif action != "clear" and not has_changes:
        return {
            "result": clarify(
                "Which eligibility criteria or selection method should I use?"
            )
        }
    if ctx.kind != "volunteer":
        if action != "update" or proposal.remove:
            return {
                "result": clarify("Describe the coordinator criteria to search for.")
            }
        return {"result": result}
    if proposal.remove and not prior:
        return {
            "result": clarify(
                "There are no current criteria to remove. Describe who should qualify."
            )
        }
    if action == "replace":
        prior = None
    values = (
        prior.criteria.model_dump(exclude_none=True)
        if prior and action != "clear"
        else {}
    )
    for field in proposal.remove:
        values.pop(field, None)
    values.update(result.additional_criteria)
    for name in ("skill_id", "min_hours", "max_hours"):
        value = getattr(result, name)
        if value is not None:
            values[name] = value
    try:
        criteria = SelectionCriteria.model_validate(values)
    except ValidationError:
        return {
            "result": ShortlistIntent(
                outcome="clarify", question="Give valid age and verified hours limits."
            )
        }
    with observability.shortlist_step("validate-shortlist-draft", "tool") as span:
        if any(
            low is not None and high is not None and low > high
            for low, high in (
                (criteria.min_age, criteria.max_age),
                (criteria.min_hours, criteria.max_hours),
            )
        ):
            return {
                "result": ShortlistIntent(
                    outcome="clarify",
                    question="The minimum exceeds the maximum. Which range should I use?",
                )
            }
        labels = await selection.criteria_labels(ctx.db, ctx.actor, criteria)
        observability.update(span, output={"filter_count": len(labels)})
    method = result.method or (prior.method if prior else None)
    capacity = result.capacity if result.method else (prior.capacity if prior else None)
    if (
        action == "update"
        and prior is not None
        and prior.method == method == "draw"
        and capacity is None
    ):
        capacity = prior.capacity
    extra = {
        key: str(value)
        for key, value in values.items()
        if key not in {"skill_id", "min_hours", "max_hours"}
    }
    question = result.question
    needs_input = False
    allow_unfiltered = not values and (
        action == "clear" or bool(prior and prior.allow_unfiltered)
    )
    if request.conversational and (
        not method or (method == "draw" and capacity is None)
    ):
        needs_input = True
        question = (
            "How many places should I draw, or should I select all eligible volunteers?"
        )
    elif (
        request.conversational
        and method == "draw"
        and not values
        and not allow_unfiltered
    ):
        needs_input = True
        question = "Who should qualify for the draw? Give the criteria or reply “no filters” to include everyone in scope."
    return {
        "result": result.model_copy(
            update={
                "skill_id": criteria.skill_id,
                "skill_name": labels.get("skill_id"),
                "min_hours": labels.get("min_hours"),
                "max_hours": labels.get("max_hours"),
                "additional_criteria": extra,
                "additional_labels": {key: labels[key] for key in extra},
                "method": method,
                "capacity": capacity,
                "question": question,
                "needs_input": needs_input,
                "allow_unfiltered": allow_unfiltered,
                "review_requested": result.review_requested and not needs_input,
            }
        )
    }


builder = StateGraph(Turn, context_schema=Context)
builder.add_node("propose", propose)
builder.add_node("resolve", resolve)
builder.add_edge(START, "propose")
builder.add_conditional_edges(
    "propose",
    lambda state: "resolve" if "proposal" in state else END,
    ["resolve", END],
)
builder.add_edge("resolve", END)
graph = builder.compile()


async def run_turn(
    context: Context, shortlist_id: uuid.UUID, request: IntentRequest
) -> ShortlistIntent:
    with context.assistant.observability.turn(
        context.actor.user_id,
        shortlist_id,
        "[shortlist turn]",
        "resolved per generation",
        "",
        name="vimo-shortlist-turn",
    ) as trace:
        prior = request.draft
        if prior is None and request.conversational and context.kind == "volunteer":
            latest = await selection.get_run(context.db, shortlist_id)
            if latest is not None:
                prior = CriteriaDraft(
                    criteria=SelectionCriteria.model_validate(latest.criteria),
                    method=latest.method,
                    capacity=latest.capacity,
                    allow_unfiltered=not latest.criteria,
                )
        try:
            with tracing_context(enabled=False):
                state = await graph.ainvoke(
                    {"request": request, "prior": prior},
                    context=context,
                    config={"callbacks": []},
                )
            result = state["result"]
            await context.db.commit()
        except Exception:
            if trace:
                observability.update(
                    trace[0], level="ERROR", status_message="Shortlist turn failed"
                )
            raise
        if trace:
            observability.update(
                trace[0],
                output={
                    "outcome": result.outcome,
                    "needs_clarification": bool(result.question),
                },
            )
        return result
