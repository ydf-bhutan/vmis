"""Run one bounded, tool-using agent turn and stream its output.

The agent is compiled per request from the tools this account may use; its
graph keeps no state between requests. Conversation memory is supplied by the
caller from PostgreSQL.
"""

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator
from typing import Any, cast

import httpx
from langchain.agents import create_agent
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    HumanMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langsmith import tracing_context

from app.modules.assistant.actions.schemas import ActionRead
from app.modules.assistant.agent.chat_models import build_model, close_model
from app.modules.assistant.agent.context import AgentContext
from app.modules.assistant.agent.events import (
    ACTION_EVENT,
    ActionProposed,
    LookupsFinished,
    ToolProgress,
    progress_for,
)
from app.modules.assistant.agent.middleware import model_middleware
from app.modules.assistant.agent.model import VimoChatModel
from app.modules.assistant.agent.prompts import system_prompt
from app.modules.assistant.agent.unsearched import must_check, with_knowledge
from app.modules.assistant.providers import ProviderConfig, ThinkingDelta
from app.modules.assistant.schemas.assistant import ChatMessage
from app.modules.assistant.services import observability
from app.modules.assistant.services.live_reply import DraftReply
from app.modules.assistant.tools.knowledge import NAME as KNOWLEDGE_TOOL
from app.modules.assistant.tools.registry import build_tools

# Each tool call uses two graph steps; this allows several lookups and an answer.
RECURSION_LIMIT = 24
# A model that wrote this much, in characters, is answering rather than looking up.
SEARCH_AFTER = 80

AgentOutput = str | ThinkingDelta | ActionProposed | ToolProgress | LookupsFinished


def _history(messages: list[ChatMessage]):
    return [
        HumanMessage(content=message.content)
        if message.role == "user"
        else AIMessage(content=message.content)
        for message in messages
    ]


async def stream_agent(
    config: ProviderConfig,
    messages: list[ChatMessage],
    client: httpx.AsyncClient,
    context: AgentContext | None = None,
) -> AsyncGenerator[AgentOutput, None]:
    """Stream answer text, thinking, lookup progress and server-made proposals.

    Without a context (no authenticated actor) the model answers without tools.
    """
    model = build_model(config, client) if context else VimoChatModel(config, client)
    instructions = system_prompt(context, messages[-1].content) if context else None
    try:
        # Disable external LangSmith tracing regardless of inherited configuration.
        with tracing_context(enabled=False):
            agent = create_agent(
                model=model,
                tools=build_tools(context) if context else [],
                system_prompt=instructions,
                middleware=model_middleware(config) if context else [],
            )
            # Report evidence never goes to external tracing.
            callback = (
                None
                if context and context.evidence.reporting_enabled
                else observability.callback()
            )
            if context is None or not must_check(context, messages):
                async for output in _stream(agent, messages, callback):
                    yield output
                return
            draft = _draft(agent, context, messages, instructions or "", callback)
            try:
                async for output in draft:
                    yield output
            finally:
                await draft.aclose()
    finally:
        if context:
            await close_model(model)


async def _draft(
    agent: Any,
    context: AgentContext,
    messages: list[ChatMessage],
    instructions: str,
    callback: Any,
) -> AsyncGenerator[AgentOutput, None]:
    """Hold the words until a lookup starts. Without one, VMIS looks first.

    The Knowledge Base is searched while the model goes on writing. When it has nothing,
    the reply appears at once and continues live; otherwise the model answers again.
    """
    queue: asyncio.Queue[AgentOutput | Exception | None] = asyncio.Queue()

    async def write() -> None:
        try:
            async for output in _stream(agent, messages, callback):
                await queue.put(output)
            await queue.put(None)
        except Exception as exc:  # noqa: BLE001 - Raised again for the caller below.
            await queue.put(exc)

    writer = asyncio.create_task(write())
    waiting: asyncio.Task[AgentOutput | Exception | None] | None = None
    search: asyncio.Task[list[ChatMessage] | None] | None = None
    reply: DraftReply | None = None
    held = ""
    looked_up = finished = False
    answered = None
    try:
        while True:
            if (
                search is None
                and not looked_up
                and (finished or len(held.strip()) >= SEARCH_AFTER)
            ):
                yield progress_for(KNOWLEDGE_TOOL)
                search = asyncio.create_task(with_knowledge(context, messages))
            searching = search if reply is None and not looked_up else None
            if finished and searching is None:
                break
            if waiting is None and not finished:
                waiting = asyncio.create_task(queue.get())
            await asyncio.wait(
                [task for task in (waiting, searching) if task is not None],
                return_when=asyncio.FIRST_COMPLETED,
            )
            if searching is not None and searching.done():
                answered = searching.result()
                yield LookupsFinished()
                if answered is not None:
                    break
                known = [instructions, *(item.content for item in messages)]
                reply = DraftReply(known)
                if text := reply.add(held):
                    yield text
            if waiting is None or not waiting.done():
                continue
            output = waiting.result()
            waiting = None
            if isinstance(output, Exception):
                raise output
            if output is None:
                finished = True
            elif isinstance(output, ThinkingDelta):
                yield output
            elif not isinstance(output, str):
                if not looked_up:
                    # The model looks something up itself, so its words can be shown.
                    looked_up = True
                    if search is not None and not search.done():
                        search.cancel()
                    if text := reply.finish() if reply else held:
                        yield text
                yield output
            elif looked_up:
                yield output
            elif reply is None:
                held += output
            else:
                if text := reply.add(output):
                    yield text
                if reply.failed:
                    break
        if (
            reply is not None
            and not looked_up
            and (text := reply.finish() + reply.ending())
        ):
            yield text
    finally:
        tasks = [task for task in (writer, waiting, search) if task is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    if answered is not None:
        async for output in _stream(agent, answered, callback):
            yield output


async def _stream(
    agent: Any, messages: list[ChatMessage], callback: Any
) -> AsyncIterator[AgentOutput]:
    """Run the agent once over these messages."""
    run_config = RunnableConfig(recursion_limit=RECURSION_LIMIT)
    if callback is not None:
        run_config["callbacks"] = [callback]
    stream = cast(
        AsyncIterator[tuple[str, Any]],
        agent.astream(
            {"messages": _history(messages)},
            stream_mode=["messages", "custom"],
            config=run_config,
        ),
    )
    waiting = 0
    async for mode, item in stream:
        if mode == "custom":
            if isinstance(item, dict) and item.get("type") == ACTION_EVENT:
                yield ActionProposed(ActionRead.model_validate(item["action"]))
            continue
        chunk, _metadata = item
        if isinstance(chunk, ToolMessage):
            waiting -= 1
            if waiting == 0:
                yield LookupsFinished()
            continue
        if not isinstance(chunk, AIMessageChunk):
            continue
        for call in chunk.tool_call_chunks:
            # Only the first chunk of a streamed call carries its name.
            if name := call.get("name"):
                waiting += 1
                yield progress_for(name)
        for typed_block in chunk.content_blocks:
            block = cast(dict[str, Any], typed_block)
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                yield block["text"]
            elif block.get("type") == "reasoning" and isinstance(
                block.get("reasoning"), str
            ):
                yield ThinkingDelta(block["reasoning"])
