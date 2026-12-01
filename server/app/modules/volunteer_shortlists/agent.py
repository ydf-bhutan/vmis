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
from app.modules.assistant.agent.capabilities import is_guidance_request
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
    direct_followup,
    explains_selection,
    interpret,
    private_request,
    resolve_proposal,
    unsupported,
)
from .schemas import RankingPreferences, SelectionCriteria, ShortlistKind


class Turn(TypedDict, total=False):
    request: IntentRequest
    prior: CriteriaDraft | None
    proposal: ProposedIntent
    result: ShortlistIntent
    prior_from_selection: bool


@dataclass(frozen=True)
class Context:
    db: AsyncSession
    actor: WorkflowActor
    kind: ShortlistKind
    settings: Settings
    assistant: AssistantRuntime
    shortlist_id: uuid.UUID | None = None
    shortlist_name: str = ""
    shortlist_purpose: str = ""


def explain_selection() -> ShortlistIntent:
    return ShortlistIntent(
        outcome="inform",
        reply=(
            "A ranked selection fills the main places first. If you ask for a waitlist, "
            "the next eligible volunteers become alternates in the same shortlist. "
            "For example, 2 places and 3 alternates would save up to 2 selected volunteers "
            "and up to 3 alternates. If you include everyone who qualifies, there’s no waitlist."
        ),
    )


def route(state: Turn, runtime: Runtime[Context]) -> Turn:
    ctx = runtime.context
    request = state["request"]
    prior = state.get("prior")
    if (
        request.conversational
        and ctx.kind == "volunteer"
        and (prior is not None or request.pending_request)
        and explains_selection(request.request)
    ):
        return {"result": explain_selection()}
    if request.conversational and is_guidance_request(request.request):
        return {"result": ShortlistIntent(outcome="general")}
    if private_request(request.request):
        return {
            "result": unsupported(
                "Use eligibility criteria only. Leave out personal names, dates of birth, IDs and contact details."
            )
        }
    direct = direct_followup(request, prior) if ctx.kind == "volunteer" else None
    if direct is not None:
        return {"proposal": direct}
    return {}


async def propose(state: Turn, runtime: Runtime[Context]) -> Turn:
    ctx = runtime.context
    request = state["request"]
    prior = state.get("prior")
    model_context = None
    if request.conversational:
        if prior:
            selection.validate_permissions(ctx.actor, prior.criteria)
            selection.validate_ranking_permissions(
                ctx.actor, selection.needs_participation_evidence(prior.ranking)
            )
        model_context = {
            "name": ctx.shortlist_name
            if not private_request(ctx.shortlist_name)
            else "",
            "purpose": ctx.shortlist_purpose
            if not private_request(ctx.shortlist_purpose)
            else "",
            "capacity": prior.capacity if prior else None,
            "waitlist_capacity": prior.waitlist_capacity if prior else None,
            "ranking": prior.ranking if prior else [],
            "preferred_min_events": prior.preferences.preferred_min_events
            if prior
            else None,
            "criteria": prior.criteria.model_dump(
                mode="json", exclude=set(selection.CATALOGS), exclude_none=True
            )
            if prior
            else {},
            "pending_request": request.pending_request
            if request.pending_request and not private_request(request.pending_request)
            else None,
            "pending_question": request.pending_question
            if request.pending_question
            and not private_request(request.pending_question)
            else None,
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
                **(
                    {"shortlist_context": model_context}
                    if model_context is not None
                    else {}
                ),
            )
        observability.update(
            span, output={"outcome": proposal.outcome}, usage_details=usage or None
        )
    return {"proposal": proposal}


async def resolve(state: Turn, runtime: Runtime[Context]) -> Turn:
    ctx = runtime.context
    request = state["request"]
    proposal = state["proposal"]
    if (
        proposal.outcome == "match"
        and proposal.action == "explain_selection"
        and request.conversational
        and ctx.kind == "volunteer"
    ):
        return {"result": explain_selection()}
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
        or result.waitlist_capacity is not None
        or proposal.ranking is not None
        or result.preferences.preferred_location_id
        or result.preferences.preferred_min_events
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
        if action == "review" and state.get("prior_from_selection"):
            return {
                "result": clarify(
                    "That selection is already saved. Tell me what you want to change before running a new selection."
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
    ranking = (
        result.ranking
        if proposal.ranking is not None
        else (prior.ranking[:] if prior else [])
    )
    preference_values = prior.preferences.model_dump(exclude_none=True) if prior else {}
    preference_values.update(result.preferences.model_dump(exclude_none=True))
    for signal, field in (
        ("preferred_location", "preferred_location_id"),
        ("event_threshold", "preferred_min_events"),
    ):
        if getattr(result.preferences, field) is not None and signal not in ranking:
            ranking.append(signal)
        if signal not in ranking:
            preference_values.pop(field, None)
        elif field not in preference_values:
            return {
                "result": clarify(
                    "Which location or event threshold should I give preference to?"
                )
            }
    preferences = RankingPreferences.model_validate(preference_values)
    method = (
        result.method
        or ("ranked" if result.waitlist_capacity is not None else None)
        or ("ranked" if ranking else None)
        or (prior.method if prior else None)
    )
    if request.conversational and method == "draw":
        method = "ranked"
    capacity = result.capacity
    if (
        prior is not None
        and (prior.method == method or (prior.method == "draw" and method == "ranked"))
        and capacity is None
    ):
        capacity = prior.capacity
    if method == "all":
        if result.waitlist_capacity is not None:
            return {
                "result": clarify(
                    "A waitlist needs a limited number of main places. How many should I fill?"
                )
            }
        ranking = []
        preferences = RankingPreferences()
    waitlist_capacity = (
        result.waitlist_capacity
        if result.waitlist_capacity is not None
        else prior.waitlist_capacity
        if prior is not None and method == "ranked"
        else None
    )
    if method == "ranked" and not ranking and proposal.ranking is None:
        if criteria.min_events is not None:
            ranking = ["attended_events"]
        elif (
            criteria.min_hours is not None and criteria.min_hours != criteria.max_hours
        ) or (waitlist_capacity is not None and "hours.read" in ctx.actor.permissions):
            ranking = ["verified_hours"]
    selection.validate_ranking_permissions(
        ctx.actor, selection.needs_participation_evidence(ranking)
    )
    extra = {
        key: str(value)
        for key, value in criteria.model_dump(mode="json", exclude_none=True).items()
        if key not in {"skill_id", "min_hours", "max_hours"}
    }
    question = result.question
    needs_input = False
    allow_unfiltered = not values and (
        action == "clear" or bool(prior and prior.allow_unfiltered)
    )
    if request.conversational and not method:
        needs_input = True
        question = "Would you like to include everyone who matches, or rank volunteers for a limited number of places? You can also tell me how many you need."
    elif request.conversational and method == "ranked" and capacity is None:
        needs_input = True
        question = "How many main places should I fill?"
    elif (
        request.conversational
        and method == "ranked"
        and not ranking
        and waitlist_capacity is None
    ):
        needs_input = True
        question = "What should I prioritize for these places: verified hours, event attendance, or another requirement?"
    changed = [
        key
        for key, value in criteria.model_dump(exclude_none=True).items()
        if prior is None or getattr(prior.criteria, key) != value
    ]
    reply = None
    if action == "clear":
        reply = "I cleared the eligibility filters."
    elif action not in {"show", "review"}:
        if changed == ["min_hours"]:
            reply = f"I'll look for volunteers with at least {labels['min_hours']} verified hours."
        elif changed == ["max_hours"]:
            reply = f"I'll look for volunteers with at most {labels['max_hours']} verified hours."
        elif changed == ["organization_id"]:
            reply = f"I'll look for volunteers from {labels['organization_id']}."
        elif changed:
            reply = "I've updated the requirements below."
        elif proposal.remove:
            reply = "I've removed the requested filters. The draft shows what's still required."
        elif result.method == "all":
            reply = "I'll include everyone who meets the requirements."
        elif proposal.ranking is not None or result.preferences.model_fields_set:
            reply = "I've updated the ranking priorities."
    if capacity is not None and (
        result.capacity is not None or result.waitlist_capacity is not None
    ):
        if waitlist_capacity is None:
            plan = f"I'll rank the eligible volunteers for {capacity} {'place' if capacity == 1 else 'places'}."
        else:
            waitlist = (
                f"up to {waitlist_capacity} on the waitlist"
                if waitlist_capacity
                else "no waitlist"
            )
            plan = (
                f"I'll prepare a review for up to {capacity} selected and {waitlist}."
            )
        reply = f"{reply} {plan}" if reply else plan
    if reply and question:
        reply = f"{reply} {question}"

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
                "waitlist_capacity": waitlist_capacity,
                "ranking": ranking,
                "preferences": preferences,
                "preference_labels": await selection.ranking_labels(
                    ctx.db, ctx.actor, preferences
                ),
                "question": question,
                "reply": reply,
                "needs_input": needs_input,
                "allow_unfiltered": allow_unfiltered,
                "review_requested": (
                    result.review_requested
                    or (request.conversational and result.method == "all")
                    or (
                        request.conversational
                        and method == "ranked"
                        and (
                            result.capacity is not None
                            or result.waitlist_capacity is not None
                        )
                    )
                )
                and not needs_input,
            }
        )
    }


builder = StateGraph(Turn, context_schema=Context)
builder.add_node("route", route)
builder.add_node("propose", propose)
builder.add_node("resolve", resolve)
builder.add_edge(START, "route")
builder.add_conditional_edges(
    "route",
    lambda state: (
        END if "result" in state else "resolve" if "proposal" in state else "propose"
    ),
    [END, "resolve", "propose"],
)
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
        prior_from_selection = False
        if prior is None and request.conversational and context.kind == "volunteer":
            latest = await selection.get_run(context.db, shortlist_id)
            if latest is not None:
                prior_from_selection = True
                prior = CriteriaDraft(
                    criteria=SelectionCriteria.model_validate(latest.criteria),
                    method=latest.method,
                    capacity=latest.capacity,
                    waitlist_capacity=latest.waitlist_capacity,
                    ranking=latest.ranking,
                    preferences=RankingPreferences.model_validate(latest.preferences),
                    allow_unfiltered=not latest.criteria,
                )
        try:
            with tracing_context(enabled=False):
                state = await graph.ainvoke(
                    {
                        "request": request,
                        "prior": prior,
                        "prior_from_selection": prior_from_selection,
                    },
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
