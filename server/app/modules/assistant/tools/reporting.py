"""Scoped live report evidence for metrics, comparisons and drafts."""

import asyncio
from urllib.parse import urlsplit
from uuid import UUID

from app.db.session import get_session_factory
from app.modules.assistant.agent.context import AgentContext, ToolError
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools.common import allows_private_excerpts, vimo_tool
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.permissions.services.authorization import get_current_user
from app.modules.reports.schemas.assistant import ReportContext, ReportQuestion
from app.modules.reports.services.annual_work_plan import business_today
from app.modules.reports.services.assistant import read_reporting_evidence
from app.modules.reports.services.assistant_access import (
    get_vimo_report_access,
    report_access_is_current,
)
from app.modules.reports.services.assistant_filters import CatalogMatchError

MAX_REPORT_LOOKUPS = 3
_SCOPE_CHANGED = (
    "Report access changed during lookup. Stop and ask the user to try again."
)


def report_sources(value):
    if isinstance(value, dict):
        if "href" in value and "label" in value:
            yield value["href"], value["label"]
        else:
            for child in value.values():
                yield from report_sources(child)
    elif isinstance(value, list):
        for child in value:
            yield from report_sources(child)


def build(context: AgentContext):
    evidence = context.evidence
    lookups = 0
    include_excerpt = allows_private_excerpts(context.config)

    async def run(**arguments):
        nonlocal lookups
        evidence.reporting_attempted = True
        lookups += 1
        if lookups > MAX_REPORT_LOOKUPS:
            raise ToolError(
                "The report lookup limit for this reply was reached. Use the "
                "evidence already returned."
            )
        question = ReportQuestion.model_validate(arguments)
        try:
            async with asyncio.timeout(12), get_session_factory()() as db:
                user = await get_current_user(context.credentials, db, context.settings)
                access = await get_vimo_report_access(db, user)
                if access is None:
                    raise ToolError("Report access is unavailable for this account.")
                digest = await access.digest(db)
                if evidence.report_scope not in (None, digest):
                    raise ToolError(_SCOPE_CHANGED)
                evidence.report_scope = digest
                result = await read_reporting_evidence(
                    db,
                    access,
                    question,
                    context.report_context,
                    include_excerpt=include_excerpt,
                )
        except CatalogMatchError as exc:
            raise ToolError(str(exc)) from None
        except ValueError:
            raise ToolError(
                "The report criteria or stored data could not be read. Ask the user "
                "to refine the request."
            ) from None
        sources = dict(report_sources(result))
        event_ids = set(result.pop("_performance_event_ids", [])) | {
            UUID(urlsplit(href).path.rsplit("/", 1)[1])
            for href in sources
            if href.startswith("/dashboard/events/")
        }
        async with asyncio.timeout(3), get_session_factory()() as db:
            user = await get_current_user(context.credentials, db, context.settings)
            if not await report_access_is_current(db, user, digest, event_ids):
                raise ToolError(_SCOPE_CHANGED)

        if "filters" in result:
            filters = {k: v for k, v in result["filters"].items() if k != "period"}
            evidence.report_context = ReportContext(dataset=question.dataset, **filters)
        else:
            today = business_today()
            evidence.report_context = ReportContext(
                dataset="work_plan", year=result["year"], date_from=today, date_to=today
            )
        evidence.report_sources.update(sources)
        if question.dataset == "activity" and "comparison" in result:
            evidence.required_report_sources.update(
                href for href, _ in report_sources(result.get("sources", []))
            )
        evidence.report_events.update(event_ids)
        result["narrative_mode"] = (
            "bounded_excerpts" if include_excerpt else "topic_mentions"
        )
        return result

    return vimo_tool(
        context,
        name="read_vmis_reports",
        description=(
            "Read live VMIS reports for a question, comparison, investigation, "
            "quality review or draft.\n\n"
            "activity covers events, registrations, verified attendance, unique "
            "volunteers and pending verification. Request include_records for approved "
            "report topics and evidence gaps, or check_unusual for a historical "
            "baseline.\nyvia covers saved Y-VIA reports, topics, evidence and recorded "
            "finances.\nupshift covers monthly check-ins, projects, lessons, support "
            "and evidence.\nwork_plan covers administrator-only annual plan progress "
            "and activity evidence.\nUse exact dates for requested windows and "
            "compare_with for a second window. Use catalog names for Organization / "
            "Institution, Dzongkhag and event type filters. Use all_organizations only "
            "when the user explicitly wants to clear a selected Organization / "
            "Institution."
        ),
        args_schema=ReportQuestion,
        run=run,
    )


def _reporting_enabled(context: AgentContext) -> bool:
    # Set by the stream from the caller's live report scope and capability.
    return context.evidence.reporting_enabled


SPECS = (
    ToolSpec("read_vmis_reports", Capability.REPORTING, build, when=_reporting_enabled),
)
