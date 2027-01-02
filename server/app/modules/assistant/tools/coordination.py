"""Managed-event coordination: lists, overviews, feedback and report preparation.

Every lookup applies the event domain's visibility rules for the current actor.
Answers record the events they used so saved replies are rechecked on replay.
"""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.modules.assistant.agent.context import (
    AgentContext,
    LiveActor,
    live_actor,
    require_permissions,
)
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools import projections
from app.modules.assistant.tools.common import (
    allows_private_excerpts,
    clip,
    vimo_tool,
)
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.events.repositories import events as events_repo
from app.modules.events.repositories import registrations as registrations_repo
from app.modules.events.repositories import reports as reports_repo
from app.modules.events.schemas.event import EventRead
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services import event_feedback as event_feedback_service
from app.modules.events.services import event_report_views as event_report_views_service
from app.modules.events.services import event_views as event_views_service
from app.shared.responses import PaginationParams

MANAGE = "events.read"
REPORT_FIELDS = {
    "event_summary": "Event summary",
    "activity_key_outcomes": "Key outcomes",
    "results_challenges": "Results and challenges",
    "activity_partners": "Partners",
    "challenges_risks": "Challenges and risks",
    "opportunities": "Opportunities",
    "upcoming_plans": "Upcoming plans",
    "testimonials": "Testimonials",
    "media_links": "Media links",
}


class ManagedEventQuery(BaseModel):
    timeframe: Literal["upcoming", "past", "all"] = "upcoming"
    status: (
        Literal[
            "DRAFT",
            "PENDING_APPROVAL",
            "OPEN",
            "FULL",
            "REJECTED",
            "COMPLETED",
            "CANCELLED",
        ]
        | None
    ) = None
    search: str | None = Field(default=None, max_length=120)
    limit: int = Field(default=5, ge=1, le=10)


class EventLookup(BaseModel):
    event_id: UUID = Field(description="The event_id returned by an earlier lookup.")


async def visible_event(actor: LiveActor, event_id: UUID) -> EventRead:
    """Load an event with the same read-only visibility check as the event page."""
    event = await events_repo.get_event(actor.db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_access_service.event_visibility_context(
        actor.db, actor.user_id
    )
    await event_access_service.require_event_visible(
        actor.db,
        event,
        actor.user_id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    (
        registered,
        withdrawn,
        participated,
        absent,
        review,
        _gender,
    ) = await registrations_repo.participant_summary_counts(actor.db, event.id)
    return event_views_service.event_read(
        event,
        registered_count=registered,
        withdrawn_count=withdrawn,
        participated_count=participated,
        absent_count=absent,
        attendance_review_count=review,
    )


def attendance(item: EventRead) -> dict:
    return {
        "registered": item.registered_count,
        "withdrawn": item.withdrawn_count,
        "present": item.participated_count,
        "absent": item.absent_count,
        "not_yet_marked": max(
            item.registered_count - item.participated_count - item.absent_count, 0
        ),
        "awaiting_attendance_review": item.attendance_review_count,
    }


async def feedback_facts(actor: LiveActor, item: EventRead, include_text: bool) -> dict:
    summary = await event_feedback_service.summarize_event_feedback(
        actor.db, item.id, actor.user_id
    )
    prompts = {
        str(question.id): question.prompt for question in item.feedback_questions
    }
    questions = []
    for key, value in summary.questions.items():
        entry: dict = {
            "question": prompts.get(key, "Question"),
            "answered": value.answered_count,
        }
        if value.option_counts:
            entry["options"] = value.option_counts
        if value.text_answers:
            entry["written_answers"] = (
                [clip(text, 300) for text in value.text_answers[:15]]
                if include_text
                else len(value.text_answers)
            )
        questions.append(entry)
    return {
        "responses": summary.total_responses,
        "ratings": {
            prompts.get(key, "Overall rating"): {
                "average": rating.average,
                "distribution": rating.distribution,
            }
            for key, rating in summary.ratings.items()
        },
        "questions": questions,
        "written_answers_included": include_text,
    }


def build_list(context: AgentContext):
    async def run(timeframe: str, status: str | None, search: str | None, limit: int):
        now = datetime.now(UTC)
        async with live_actor(context, Capability.COORDINATION) as actor:
            require_permissions(actor, MANAGE)
            is_admin, can_review = await event_access_service.event_visibility_context(
                actor.db, actor.user_id
            )
            events, meta = await events_repo.list_events(
                actor.db,
                PaginationParams(page=1, page_size=limit),
                search=(search or "").strip() or None,
                status=status,
                approval_status=None,
                sort_by="start_at",
                sort_order="desc" if timeframe == "past" else "asc",
                actor_id=actor.user_id,
                is_admin=is_admin,
                can_review=can_review,
                mine=True,
                start_at_from=now if timeframe == "upcoming" else None,
                start_at_to=now if timeframe == "past" else None,
            )
            ids = [event.id for event in events]
            context.record_managed_events(set(ids))
            counts = await registrations_repo.participant_counts(actor.db, ids)
            reports = await reports_repo.report_statuses(actor.db, ids)
        items = []
        for event in events:
            registered, participated = counts.get(event.id, (0, 0))
            view = projections.managed_event(
                event_views_service.event_read(
                    event,
                    registered_count=registered,
                    participated_count=participated,
                )
            )
            view["report"] = reports.get(event.id, "NOT_STARTED")
            items.append(view)
        return {
            "timeframe": timeframe,
            "total_matches": meta.total_items,
            "events": items,
            "events_page": {"label": "Events", "href": "/dashboard/events"},
        }

    return vimo_tool(
        context,
        name="list_managed_events",
        description=(
            "List events the user created or co-manages, with status, approval, "
            "attendance and report status."
        ),
        args_schema=ManagedEventQuery,
        run=run,
    )


def build_overview(context: AgentContext):
    async def run(event_id: UUID):
        async with live_actor(context, Capability.COORDINATION) as actor:
            require_permissions(actor, MANAGE)
            item = await visible_event(actor, event_id)
            context.record_managed_events({item.id})
            report = await reports_repo.get_event_report(actor.db, item.id)
        return {
            **projections.managed_event(item),
            "description": clip(item.description, 600),
            "approval_comment": clip(item.approval_comment, 300),
            "change_request_pending": item.change_request_pending,
            "registration_closes": item.registration_closes_at,
            "attendance": attendance(item),
            "report": report.status if report else "NOT_STARTED",
            "feedback_questions": len(item.feedback_questions),
        }

    return vimo_tool(
        context,
        name="get_managed_event_overview",
        description=(
            "Read a managed event's status, approval, attendance counts and report "
            "status. Use it for attendance follow-up."
        ),
        args_schema=EventLookup,
        run=run,
    )


def build_feedback(context: AgentContext):
    include_text = allows_private_excerpts(context.config)

    async def run(event_id: UUID):
        async with live_actor(context, Capability.COORDINATION) as actor:
            require_permissions(actor, MANAGE)
            item = await visible_event(actor, event_id)
            context.record_managed_events({item.id})
            facts = await feedback_facts(actor, item, include_text)
        return {
            "event": item.title,
            **facts,
            "link": projections.managed_event_link(item.id),
        }

    return vimo_tool(
        context,
        name="summarize_event_feedback",
        description=(
            "Summarize participant feedback for a managed event: response count, "
            "ratings and answer counts per question."
        ),
        args_schema=EventLookup,
        run=run,
    )


def build_report_preparation(context: AgentContext):
    include_text = allows_private_excerpts(context.config)

    async def run(event_id: UUID):
        async with live_actor(context, Capability.COORDINATION) as actor:
            require_permissions(actor, MANAGE)
            item = await visible_event(actor, event_id)
            context.record_managed_events({item.id})
            report = await event_report_views_service.read_event_report(
                actor.db, item.id, actor.user_id
            )
            feedback = await feedback_facts(actor, item, include_text)
        recorded = report.model_dump() if report else {}
        return {
            "event": {
                **projections.managed_event(item),
                "description": clip(item.description, 800),
                "focus_areas": [entry.name for entry in item.focus_areas],
                "sdgs": [entry.name for entry in item.sdgs],
            },
            "attendance": attendance(item),
            "feedback": feedback,
            "report": {
                "status": report.status if report else "NOT_STARTED",
                "review_comment": clip(report.review_comment, 300) if report else None,
                "completed_sections": {
                    label: clip(recorded[field], 400)
                    for field, label in REPORT_FIELDS.items()
                    if recorded.get(field, "").strip()
                },
                "empty_sections": [
                    label
                    for field, label in REPORT_FIELDS.items()
                    if not recorded.get(field, "").strip()
                ],
            },
            "can_edit_report": item.created_by_user_id == actor.user_id
            and "events.update" in actor.permissions,
            "report_page": projections.managed_event_link(item.id),
        }

    return vimo_tool(
        context,
        name="prepare_event_report",
        description=(
            "Gather recorded facts for drafting a managed event's report: attendance, "
            "feedback and which report sections are still empty. Draft wording only "
            "from these facts; the user saves the report in the event's report form."
        ),
        args_schema=EventLookup,
        run=run,
    )


SPECS = (
    ToolSpec(
        "list_managed_events",
        Capability.COORDINATION,
        build_list,
        permissions=(MANAGE,),
    ),
    ToolSpec(
        "get_managed_event_overview",
        Capability.COORDINATION,
        build_overview,
        permissions=(MANAGE,),
    ),
    ToolSpec(
        "summarize_event_feedback",
        Capability.COORDINATION,
        build_feedback,
        permissions=(MANAGE,),
    ),
    ToolSpec(
        "prepare_event_report",
        Capability.COORDINATION,
        build_report_preparation,
        permissions=(MANAGE,),
    ),
)
