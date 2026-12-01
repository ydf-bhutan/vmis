"""Explicit, authenticated tools available to the Vimo agent."""

import asyncio
import json
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from langchain_core.tools import BaseTool, tool
from langgraph.config import get_stream_writer
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.agent.capabilities import (
    SHORTLIST_FORBIDDEN,
    SHORTLIST_READY,
    can_shortlist,
)
from app.modules.assistant.guidance import embeddings, search
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.services import observability
from app.modules.assistant.services.capability_access import (
    Capability,
    require_capability,
)
from app.modules.assistant.services.evidence import Evidence
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.permissions.services.authorization import get_current_user
from app.modules.reports.annual_work_plan import business_today
from app.modules.reports.assistant import (
    CatalogMatchError,
    get_vimo_report_access,
    read_reporting_evidence,
    report_access_is_current,
)
from app.modules.reports.assistant_schemas import ReportContext, ReportQuestion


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


def create_capability_tools(
    credentials: HTTPAuthorizationCredentials,
    settings: Settings,
    client: httpx.AsyncClient | None = None,
    evidence: Evidence | None = None,
    config: ProviderConfig | None = None,
    report_context: ReportContext | None = None,
) -> list[BaseTool]:
    opened = False

    @tool
    async def open_volunteer_shortlisting() -> str:
        """Open the review workflow when the user wants to select or find volunteers by eligibility criteria."""
        nonlocal opened
        try:
            if not await can_shortlist(credentials, settings):
                return SHORTLIST_FORBIDDEN
        except HTTPException:
            return "Your session has expired. Sign in again."
        if not opened:
            opened = True
            get_stream_writer()({"type": "volunteer_shortlisting"})
        return SHORTLIST_READY

    @tool
    async def search_platform_guides(query: str) -> str:
        """Find reviewed VMIS instructions and approved links for using the platform, profile and account settings."""
        query = query.strip()
        if len(query) < 2 or len(query) > 250:
            return "Enter a platform question between 2 and 250 characters."
        try:
            # Authenticate before sending the question to the embedding service.
            async with get_session_factory()() as db:
                actor = await get_current_user(credentials, db, settings)
                permissions = await get_user_permission_codes(db, actor.id)
                await require_capability(db, Capability.GUIDANCE, permissions)
            with observability.retrieval(
                query,
                semantic_requested=client is not None,
                parent_run_id=observability.tool_parent_run_id(),
            ) as span:
                vector = None
                if client is not None:
                    try:
                        vector = (
                            await embeddings.embed(
                                client, settings, [query], query=True
                            )
                        )[0]
                    except embeddings.EmbeddingUnavailable:
                        pass
                diagnostics: dict = {}
                guides = await search.search_guides(
                    client,
                    settings,
                    query,
                    permissions,
                    vector,
                    diagnostics=diagnostics,
                )
                async with get_session_factory()() as db:
                    actor = await get_current_user(credentials, db, settings)
                    current_permissions = await get_user_permission_codes(db, actor.id)
                    await require_capability(
                        db, Capability.GUIDANCE, current_permissions
                    )
                allowed_ids = {
                    guide.id
                    for guide in search.GUIDES
                    if search.allowed(guide, current_permissions)
                }
                guides = [guide for guide in guides if guide["id"] in allowed_ids]
                if evidence is not None:
                    returned_ids = {guide["id"] for guide in guides}
                    evidence.guides.update(
                        (guide.id, guide.version)
                        for guide in search.GUIDES
                        if guide.id in returned_ids
                    )
                for key in ("semantic_scores", "keyword_ranks"):
                    if key in diagnostics:
                        diagnostics[key] = {
                            k: v
                            for k, v in diagnostics[key].items()
                            if k in allowed_ids
                        }
                observability.update(
                    span,
                    output=guides,
                    metadata={**diagnostics, "embedding_available": vector is not None},
                )
            if not guides:
                return "No reviewed guide is available for this question. Ask for clarification or say you cannot find reliable instructions."
            return json.dumps({"guides": guides}, ensure_ascii=True)
        except HTTPException as exc:
            return (
                "Your session has expired. Sign in again."
                if exc.status_code == 401
                else "Platform guidance is unavailable for this account."
            )
        except SQLAlchemyError:
            return "Platform guidance is temporarily unavailable. Do not invent instructions."

    tools = [search_platform_guides, open_volunteer_shortlisting]
    if evidence is None or not evidence.reporting_enabled:
        return tools

    calls = 0
    include_excerpt = (
        config is not None
        and config.provider == "ollama"
        and urlsplit(config.url).hostname in {"127.0.0.1", "::1"}
    )

    @tool(args_schema=ReportQuestion)
    async def read_vmis_reports(**arguments) -> str:
        """Read live VMIS reports for a question, comparison, investigation, quality review or draft.

        activity covers events, registrations, verified attendance, unique volunteers and
        pending verification. Request include_records for approved report topics and evidence
        gaps, or check_unusual for a historical baseline.
        yvia covers saved Y-VIA reports, topics, evidence and recorded finances.
        upshift covers monthly check-ins, projects, lessons, support and evidence.
        work_plan covers administrator-only annual plan progress and activity evidence.
        Use exact dates for requested windows and compare_with for a second window.
        Use catalog names for Organization / Institution, Dzongkhag and event type filters.
        Use all_organizations only when the user explicitly wants to clear a selected Organization / Institution.
        """
        nonlocal calls
        evidence.reporting_attempted = True
        calls += 1
        if calls > 3:
            return "The report lookup limit for this reply was reached. Use the evidence already returned."
        try:
            question = ReportQuestion.model_validate(arguments)
            async with asyncio.timeout(18), get_session_factory()() as db:
                user = await get_current_user(credentials, db, settings)
                access = await get_vimo_report_access(db, user)
                if access is None:
                    return "Report access is unavailable for this account."
                digest = await access.digest(db)
                if evidence.report_scope not in (None, digest):
                    return "Report access changed during lookup. Stop and ask the user to try again."
                evidence.report_scope = digest
                result = await read_reporting_evidence(
                    db,
                    access,
                    question,
                    report_context,
                    include_excerpt=include_excerpt,
                )
            sources = dict(report_sources(result))
            event_ids = set(result.pop("_performance_event_ids", [])) | {
                UUID(urlsplit(href).path.rsplit("/", 1)[1])
                for href in sources
                if href.startswith("/dashboard/events/")
            }
            async with asyncio.timeout(5), get_session_factory()() as db:
                user = await get_current_user(credentials, db, settings)
                if not await report_access_is_current(db, user, digest, event_ids):
                    return "Report access changed during lookup. Stop and ask the user to try again."
        except HTTPException as exc:
            return (
                "Your session has expired. Sign in again."
                if exc.status_code == 401
                else "This report is unavailable for this account."
            )
        except CatalogMatchError as exc:
            return str(exc)
        except ValueError:
            return "The report criteria or stored data could not be read. Ask the user to refine the request."
        except (SQLAlchemyError, TimeoutError):
            return "Reports are temporarily unavailable. Do not invent results."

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
        return json.dumps(result, ensure_ascii=True, default=str)

    return [*tools, read_vmis_reports]
