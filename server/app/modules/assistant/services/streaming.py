"""Orchestrate one authenticated, bounded assistant response stream."""

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import nullcontext, suppress
from time import perf_counter

from anyio import CancelScope
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.agent.events import NameProposalEvent
from app.modules.assistant.agent.runner import stream_agent as stream_text
from app.modules.assistant.models import AssistantSettings
from app.modules.assistant.providers import (
    ProviderConfig,
    ProviderError,
    ThinkingDelta,
)
from app.modules.assistant.schemas import ChatRequest, PersistentChatRequest
from app.modules.assistant.services import (
    admission,
    conversations,
    memory,
    observability,
)
from app.modules.assistant.services.evidence import Evidence
from app.modules.permissions.services.authorization import get_current_user

# Use the application's Uvicorn logger so aggregate outcomes are emitted with
# the existing server log configuration, without chat content or credentials.
logger = logging.getLogger("uvicorn.error")


def _event(kind: str, payload: dict) -> str:
    return f"event: {kind}\ndata: {json.dumps(payload, ensure_ascii=True)}\n\n"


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
    has_proposal = False
    outcome = "interrupted"
    started_at = perf_counter()
    first_chunk_ms: int | None = None
    last_auth_check = time.monotonic()
    persistent = data if isinstance(data, PersistentChatRequest) else None
    conversation = None
    evidence = Evidence()
    compacted = None
    saved_answer: list[str] = []
    proposal_id: uuid.UUID | None = None
    queue: asyncio.Queue[str | NameProposalEvent | Exception | None] = asyncio.Queue(
        maxsize=1
    )

    async def produce() -> None:
        nonlocal compacted
        tracer = getattr(runtime, "observability", None)
        context = (
            tracer.turn(
                user_id,
                data.conversation_id
                if isinstance(data, PersistentChatRequest)
                else data.session_id,
                data.content
                if isinstance(data, PersistentChatRequest)
                else data.messages[-1].content,
                config.provider,
                config.model,
            )
            if tracer
            else nullcontext(None)
        )
        with context as trace:
            span = trace[0] if trace else None
            answer = []
            thinking = []
            proposals = []
            status = "interrupted"
            try:
                if persistent and conversation is not None:
                    async with get_session_factory()() as db:
                        batch = await memory.load_compaction_batch(db, conversation)
                    compacted = await memory.compact(
                        config, runtime.http, conversation.summary, batch
                    )
                    through = (
                        compacted.through
                        if compacted
                        else conversation.summarized_through
                    )
                    summary = compacted.summary if compacted else conversation.summary
                    async with get_session_factory()() as db:
                        actor = await get_current_user(credentials, db, settings)
                        recent, access = await memory.load_recent(
                            db, actor, conversation, through
                        )
                    turns = memory.messages_for_model(
                        persistent.content, recent, access, evidence, summary, through
                    )
                    provider_stream = stream_text(
                        config, turns, runtime.http, credentials, settings, evidence
                    )
                else:
                    assert isinstance(data, ChatRequest)
                    provider_stream = stream_text(
                        config, data.messages, runtime.http, credentials, settings
                    )
                try:
                    async for chunk in provider_stream:
                        if span is not None:
                            if isinstance(chunk, ThinkingDelta):
                                thinking.append(chunk)
                            elif isinstance(chunk, NameProposalEvent):
                                proposals.append(chunk.proposal)
                            elif isinstance(chunk, str):
                                answer.append(chunk)
                        await queue.put(chunk)
                finally:
                    await provider_stream.aclose()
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
                        "name_proposals": proposals,
                    },
                    level="ERROR" if status == "error" else "DEFAULT",
                )

    producer: asyncio.Task[None] | None = None
    pending: asyncio.Task[str | NameProposalEvent | Exception | None] | None = None
    try:
        if persistent:
            async with get_session_factory()() as db:
                conversation = await conversations.begin_turn(db, user_id, persistent)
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
                if isinstance(chunk, NameProposalEvent):
                    has_proposal = True
                    if persistent:
                        proposal_id = uuid.UUID(chunk.proposal["proposal_id"])
                    yield _event("name_proposal", chunk.proposal)
                    continue
                if first_chunk_ms is None:
                    first_chunk_ms = round((perf_counter() - started_at) * 1000)
                output_size += len(chunk)
                if not isinstance(chunk, ThinkingDelta):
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
                yield _event(
                    "thinking" if isinstance(chunk, ThinkingDelta) else "delta",
                    {"text": chunk},
                )
        if not answer_size and not has_proposal:
            outcome = "empty_response"
            yield _event(
                "error", {"message": "The provider returned an empty response."}
            )
            return
        if persistent:
            async with get_session_factory()() as db:
                await get_current_user(credentials, db, settings)
                if not await conversations.finish_turn(
                    db,
                    user_id,
                    persistent,
                    answer="".join(saved_answer),
                    evidence=evidence.snapshot(),
                    proposal_id=proposal_id,
                    compaction=compacted,
                ):
                    raise HTTPException(
                        409, "The conversation changed. Reopen it to continue."
                    )
        outcome = "complete"
        yield _event("done", {})
    except HTTPException as exc:
        outcome = "conversation_error"
        yield _event(
            "error",
            {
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
    except Exception:  # noqa: BLE001 - Do not expose provider or infrastructure details.
        outcome = "unexpected_error"
        logger.error("vimo_stream_unexpected_failure provider=%s", config.provider)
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
                            db, user_id, persistent, compaction=compacted
                        )
                except Exception:  # noqa: BLE001 - The database lease can expire after a crash or outage.
                    logger.warning("vimo_conversation_release_failed")
            await admission.release(runtime.redis, lease)
            logger.info(
                "vimo_stream_finished provider=%s outcome=%s duration_ms=%d first_chunk_ms=%s output_chars=%d",
                config.provider,
                outcome,
                round((perf_counter() - started_at) * 1000),
                first_chunk_ms,
                output_size,
            )
