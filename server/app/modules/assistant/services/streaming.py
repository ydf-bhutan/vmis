"""Orchestrate one authenticated, bounded assistant response stream."""

import asyncio
import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import nullcontext, suppress
from dataclasses import dataclass
from time import perf_counter

from anyio import CancelScope
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.actions.service import cancel_turn_actions
from app.modules.assistant.agent.context import AgentContext, TurnRef
from app.modules.assistant.agent.events import (
    ActionProposed,
    LookupsFinished,
    ToolProgress,
)
from app.modules.assistant.agent.page import parse_page
from app.modules.assistant.agent.runner import stream_agent as stream_text
from app.modules.assistant.guidance.catalog import GUIDES, ROUTES
from app.modules.assistant.models import AssistantSettings
from app.modules.assistant.providers import (
    ProviderConfig,
    ProviderError,
    ThinkingDelta,
)
from app.modules.assistant.schemas.assistant import (
    ChatRequest,
    PersistentChatRequest,
)
from app.modules.assistant.services import (
    admission,
    conversations,
    memory,
    observability,
)
from app.modules.assistant.services.capability_access import (
    Capability,
    available_capabilities,
)
from app.modules.assistant.services.evidence import Evidence
from app.modules.assistant.services.spending import budget_scope
from app.modules.assistant.services.usage import accept_operation, finish_operation
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.permissions.services.authorization import get_current_user
from app.modules.reports.services.assistant_access import (
    get_report_access,
    report_access_is_current,
)

# Use the application's Uvicorn logger so aggregate outcomes are emitted with
# the existing server log configuration, without chat content or credentials.
logger = logging.getLogger("uvicorn.error")


StreamItem = str | ActionProposed | ToolProgress | LookupsFinished | Exception | None


@dataclass(frozen=True)
class AgentAccess:
    permissions: frozenset[str]
    capabilities: frozenset[Capability]
    has_report_scope: bool


async def load_agent_access(
    db: AsyncSession,
    credentials: HTTPAuthorizationCredentials,
    settings: Settings,
    *,
    reporting: bool,
) -> AgentAccess:
    """Read what this user may ask Vimo to do, from current grants and settings."""
    actor = await get_current_user(credentials, db, settings)
    permissions = frozenset(await get_user_permission_codes(db, actor.id))
    capabilities = await available_capabilities(db, None, permissions)
    report_access = await get_report_access(db, actor) if reporting else None
    return AgentAccess(permissions, capabilities, report_access is not None)


def _event(kind: str, payload: dict) -> str:
    return f"event: {kind}\ndata: {json.dumps(payload, ensure_ascii=True)}\n\n"


def report_reply(
    answer: str, sources: dict[str, str], required: set[str] | None = None
) -> str:
    def checked_link(match: re.Match[str]) -> str:
        label, href = match.groups()
        return f"[{sources[href]}]({href})" if href in sources else label

    answer = re.sub(
        r"!?\[([^\]\n]+)\]\(([^)\s]+)(?: +[^)\n]*)?\)", checked_link, answer
    )
    for href, label in sources.items():
        if required and href in required and f"]({href})" not in answer:
            answer += f"\n\n[{label}]({href})"
    if sources and not any(f"]({href})" in answer for href in sources):
        href, label = next(iter(sources.items()))
        answer += f"\n\n[{label}]({href})"
    return answer


async def stream_events(
    request: Request,
    data: ChatRequest | PersistentChatRequest,
    settings: Settings,
    credentials: HTTPAuthorizationCredentials,
    config: ProviderConfig,
    user_id: uuid.UUID,
    settings_version: int,
) -> AsyncIterator[str]:
    runtime = request.app.state.assistant_runtime
    try:
        lease, rejection = await admission.acquire(
            runtime.redis,
            settings.vimo_stream_namespace,
            user_id,
            settings.vimo_max_active_streams,
        )
    except admission.AdmissionUnavailable:
        logger.warning("vimo_stream_admission_unavailable")
        yield _event(
            "error",
            {"message": "Vimo is temporarily unavailable. Please try again shortly."},
        )
        return
    if lease is None:
        logger.info("vimo_stream_admission_rejected")
        yield _event(
            "error", {"message": rejection or "Vimo is busy. Please try again shortly."}
        )
        return
    output_size = 0
    answer_size = 0
    proposed_actions = 0
    outcome = "interrupted"
    started_at = perf_counter()
    first_chunk_ms: int | None = None
    first_answer_ms: int | None = None
    last_auth_check = time.monotonic()
    last_keep_alive = last_auth_check
    persistent = data if isinstance(data, PersistentChatRequest) else None
    conversation = None
    evidence = Evidence()
    context: AgentContext | None = None
    has_reporting_scope = False
    compacted = None
    compaction_failed = False
    operation_key = None
    saved_answer: list[str] = []
    queue: asyncio.Queue[StreamItem] = asyncio.Queue(maxsize=1)

    async def produce() -> None:
        nonlocal compacted, compaction_failed
        tracer = getattr(runtime, "observability", None)
        prompt = (
            data.content
            if isinstance(data, PersistentChatRequest)
            else data.messages[-1].content
        )
        report_context = persistent.report_context if persistent else None
        trace_context = (
            tracer.turn(
                user_id,
                data.conversation_id
                if isinstance(data, PersistentChatRequest)
                else data.session_id,
                prompt,
                config.provider,
                config.model,
            )
            if tracer and not has_reporting_scope and report_context is None
            else nullcontext(None)
        )
        with trace_context as trace, budget_scope(settings, get_session_factory()):
            span = trace[0] if trace else None
            answer = []
            thinking = []
            status = "interrupted"
            try:
                if persistent and conversation is not None:
                    async with get_session_factory()() as db:
                        batch = await memory.load_compaction_batch(db, conversation)
                    if batch:
                        compacted = await memory.compact(
                            config, runtime.http, conversation.summary, batch
                        )
                        compaction_failed = compacted is None
                    through = (
                        compacted.through
                        if compacted
                        else conversation.summarized_through
                    )
                    summary = compacted.summary if compacted else conversation.summary
                    async with get_session_factory()() as db:
                        actor = await get_current_user(credentials, db, settings)
                        recent, access, actions = await memory.load_recent(
                            db, actor, conversation, through
                        )
                    turns = memory.messages_for_model(
                        persistent.content,
                        recent,
                        access,
                        evidence,
                        summary,
                        through,
                        actions,
                    )
                    provider_stream = stream_text(config, turns, runtime.http, context)
                else:
                    assert isinstance(data, ChatRequest)
                    provider_stream = stream_text(
                        config, data.messages, runtime.http, context
                    )
                report_answer: list[str] = []
                shown: list[str] = []
                report_chars = 0
                try:
                    async for chunk in provider_stream:
                        if span is not None:
                            if isinstance(chunk, ThinkingDelta):
                                thinking.append(chunk)
                            elif isinstance(chunk, str):
                                answer.append(chunk)
                        if (
                            report_context
                            or evidence.reporting_attempted
                            or evidence.report_scope
                            or evidence.holds_reply
                        ) and isinstance(chunk, str):
                            if not isinstance(chunk, ThinkingDelta):
                                report_chars += len(chunk)
                                if report_chars > 48000:
                                    raise ProviderError(
                                        "The response exceeded the allowed length."
                                    )
                                report_answer.append(chunk)
                            continue
                        if isinstance(chunk, str) and not isinstance(
                            chunk, ThinkingDelta
                        ):
                            shown.append(chunk)
                        await queue.put(chunk)
                finally:
                    await provider_stream.aclose()
                if evidence.report_scope:
                    async with get_session_factory()() as db:
                        actor = await get_current_user(credentials, db, settings)
                        if not await report_access_is_current(
                            db, actor, evidence.report_scope, evidence.report_events
                        ):
                            raise HTTPException(
                                403,
                                "Report access changed. Try again with your current scope.",
                            )
                if report_answer or evidence.holds_reply:
                    reply = "".join(report_answer)
                    if evidence.reporting_attempted:
                        sources = {
                            **evidence.report_sources,
                            **{
                                ROUTES[guide.route_key]: guide.title
                                for guide in GUIDES
                                if guide.id in evidence.guides
                            },
                            **(context.guide_links if context else {}),
                        }
                        reply = report_reply(
                            reply, sources, evidence.required_report_sources
                        )
                    if evidence.holds_reply and context is not None:
                        reply = context.checked_knowledge_reply(reply)
                    await queue.put(reply)
                elif context is not None and (
                    links := context.missing_guide_links("".join(shown))
                ):
                    await queue.put(links)
                status = "complete"
            except Exception as exc:  # noqa: BLE001 - Propagate sanitized errors to the consumer.
                status = "error"
                await queue.put(exc)
            else:
                await queue.put(None)
            finally:
                observability.update(
                    span,
                    output="".join(answer)[:48000],
                    metadata={
                        "outcome": status,
                        "provider": config.provider,
                        "model": config.model,
                        "thinking": "".join(thinking)[:48000],
                    },
                    level="ERROR" if status == "error" else "DEFAULT",
                )

    producer: asyncio.Task[None] | None = None
    pending: asyncio.Task[StreamItem] | None = None
    try:
        async with get_session_factory()() as db:
            access = await load_agent_access(
                db, credentials, settings, reporting=persistent is not None
            )
            permissions, capabilities = access.permissions, access.capabilities
            if persistent:
                has_reporting_scope = access.has_report_scope
                evidence.reporting_enabled = (
                    access.has_report_scope and Capability.REPORTING in capabilities
                )
                if persistent.report_context and not evidence.reporting_enabled:
                    raise HTTPException(
                        403, "Vimo reporting is unavailable for this account."
                    )
            context = AgentContext(
                config=config,
                http=runtime.http,
                credentials=credentials,
                settings=settings,
                user_id=user_id,
                permissions=permissions,
                capabilities=capabilities,
                evidence=evidence,
                report_context=persistent.report_context if persistent else None,
                question=data.messages[-1].content
                if isinstance(data, ChatRequest)
                else data.content,
                turn=TurnRef(persistent.conversation_id, persistent.turn_id)
                if persistent
                else None,
                page=parse_page(persistent.page_path) if persistent else None,
            )
            if persistent:
                key = await accept_operation(
                    db,
                    settings,
                    user_id,
                    "chat",
                    persistent.turn_id,
                    persistent.model_dump(mode="json", exclude={"turn_id", "create"}),
                )
                conversation = await conversations.begin_turn(db, user_id, persistent)
            else:
                assert isinstance(data, ChatRequest)
                key = await accept_operation(
                    db,
                    settings,
                    user_id,
                    "chat",
                    data.request_id,
                    data.model_dump(mode="json", exclude={"request_id"}),
                )
                await db.commit()
            operation_key = key
        yield _event("start", {})
        async with asyncio.timeout(180):
            producer = asyncio.create_task(produce())
            pending = asyncio.create_task(queue.get())
            while True:
                done, _ = await asyncio.wait({pending}, timeout=10)
                if await request.is_disconnected():
                    return
                if time.monotonic() - last_auth_check >= 15:
                    try:
                        admitted = await admission.valid(runtime.redis, lease)
                    except admission.AdmissionUnavailable:
                        admitted = False
                    if not admitted:
                        outcome = "admission_lost"
                        yield _event(
                            "error",
                            {
                                "message": "Vimo is temporarily unavailable. Please try again shortly."
                            },
                        )
                        return
                    async with get_session_factory()() as check_db:
                        try:
                            await get_current_user(credentials, check_db, settings)
                        except HTTPException:
                            outcome = "session_expired"
                            yield _event(
                                "error",
                                {"message": "Your session has expired. Sign in again."},
                            )
                            return
                        current = await check_db.get(
                            AssistantSettings, 1, populate_existing=True
                        )
                        if (
                            not current
                            or not current.enabled
                            or current.version != settings_version
                        ):
                            outcome = "settings_changed"
                            yield _event(
                                "error",
                                {
                                    "message": "Vimo settings changed. Please start a new request."
                                },
                            )
                            return
                    last_auth_check = time.monotonic()
                if not done:
                    yield ": keep-alive\n\n"
                    continue
                chunk = pending.result()
                if chunk is None:
                    pending = None
                    break
                if isinstance(chunk, Exception):
                    raise chunk
                pending = asyncio.create_task(queue.get())
                if isinstance(chunk, ActionProposed):
                    proposed_actions += 1
                    yield _event("action", chunk.action.model_dump(mode="json"))
                    continue
                if isinstance(chunk, ToolProgress):
                    yield _event("progress", {"label": chunk.label})
                    continue
                if isinstance(chunk, LookupsFinished):
                    yield _event("composing", {})
                    continue
                if first_chunk_ms is None:
                    first_chunk_ms = round((perf_counter() - started_at) * 1000)
                output_size += len(chunk)
                if not isinstance(chunk, ThinkingDelta):
                    if first_answer_ms is None:
                        first_answer_ms = round((perf_counter() - started_at) * 1000)
                    answer_size += len(chunk)
                    if persistent:
                        saved_answer.append(chunk)
                if output_size > 48000:
                    outcome = "output_limit"
                    yield _event(
                        "error",
                        {"message": "The response exceeded the allowed length."},
                    )
                    return
                if isinstance(chunk, ThinkingDelta):
                    # Model reasoning can describe tools and instructions, so it
                    # never leaves the server; only keep the connection open.
                    if time.monotonic() - last_keep_alive >= 10:
                        last_keep_alive = time.monotonic()
                        yield ": keep-alive\n\n"
                    continue
                yield _event("delta", {"text": chunk})
        if not answer_size and not proposed_actions:
            outcome = "empty_response"
            yield _event(
                "error", {"message": "The provider returned an empty response."}
            )
            return
        if persistent:
            async with get_session_factory()() as db:
                actor = await get_current_user(credentials, db, settings)
                if evidence.report_scope and not await report_access_is_current(
                    db, actor, evidence.report_scope, evidence.report_events
                ):
                    raise HTTPException(
                        403, "Report access changed. Try again with your current scope."
                    )
                if not await conversations.finish_turn(
                    db,
                    user_id,
                    persistent,
                    answer="".join(saved_answer),
                    evidence=evidence.snapshot(),
                    compaction=compacted,
                    compaction_failed=compaction_failed,
                ):
                    raise HTTPException(
                        409, "The conversation changed. Reopen it to continue."
                    )
        outcome = "complete"
    except HTTPException as exc:
        outcome = "conversation_error"
        detail = exc.detail
        yield _event(
            "error",
            detail
            if isinstance(detail, dict)
            else {
                "message": exc.detail
                if isinstance(exc.detail, str)
                else "Could not open this conversation."
            },
        )
    except ProviderError as exc:
        outcome = "provider_error"
        yield _event("error", {"message": str(exc)})
    except TimeoutError:
        outcome = "timeout"
        yield _event("error", {"message": "The response timed out. Please try again."})
    except Exception as exc:  # noqa: BLE001 - Do not expose provider or infrastructure details.
        outcome = "unexpected_error"
        # The class name only: messages can carry private text.
        logger.error(
            "vimo_stream_unexpected_failure provider=%s error=%s",
            config.provider,
            type(exc).__name__,
        )
        yield _event(
            "error",
            {"message": "The response could not be completed. Please try again."},
        )
    finally:
        with CancelScope(shield=True):
            if pending:
                if not pending.done():
                    pending.cancel()
                with suppress(asyncio.CancelledError, Exception):
                    await pending
            if producer:
                if not producer.done():
                    producer.cancel()
                with suppress(asyncio.CancelledError, Exception):
                    await producer
            if persistent and conversation is not None and outcome != "complete":
                try:
                    async with asyncio.timeout(5), get_session_factory()() as db:
                        await conversations.finish_turn(
                            db,
                            user_id,
                            persistent,
                            compaction=compacted,
                            compaction_failed=compaction_failed,
                        )
                except Exception:  # noqa: BLE001 - The database lease can expire after a crash or outage.
                    logger.warning("vimo_conversation_release_failed")
                if proposed_actions:
                    try:
                        async with asyncio.timeout(5):
                            await cancel_turn_actions(
                                user_id, persistent.conversation_id, persistent.turn_id
                            )
                    except Exception:  # noqa: BLE001 - expiry still bounds unconfirmed offers.
                        logger.warning("vimo_action_cancel_failed")
            if operation_key:
                await finish_operation(operation_key, get_session_factory())
            await admission.release(runtime.redis, lease)
            logger.info(
                "vimo_stream_finished provider=%s outcome=%s duration_ms=%d first_chunk_ms=%s output_chars=%d first_answer_ms=%s",
                config.provider,
                outcome,
                round((perf_counter() - started_at) * 1000),
                first_chunk_ms,
                output_size,
                first_answer_ms,
            )
    if outcome == "complete":
        yield _event("done", {})
