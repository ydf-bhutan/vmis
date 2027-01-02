"""LangChain chat model backed by Vimo's existing provider adapters."""

from collections.abc import AsyncIterator
from typing import Any

import httpx
from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)
from langchain_core.outputs import ChatGenerationChunk, ChatResult
from pydantic import PrivateAttr

from app.modules.assistant.providers import ProviderConfig, ThinkingDelta, stream_text
from app.modules.assistant.schemas.assistant import ChatMessage


class VimoChatModel(BaseChatModel):
    """Bridge model streams to LangChain without exposing credentials to tracing."""

    _provider: ProviderConfig = PrivateAttr()
    _client: httpx.AsyncClient = PrivateAttr()

    def __init__(self, provider: ProviderConfig, client: httpx.AsyncClient):
        super().__init__(cache=False, verbose=False)
        self._provider = provider
        self._client = client

    @property
    def _llm_type(self) -> str:
        return "vmis-vimo-provider"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        raise NotImplementedError("Vimo supports asynchronous streaming only")

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        turns = []
        for message in messages:
            if isinstance(message, SystemMessage):
                continue
            if isinstance(message, HumanMessage) and isinstance(message.content, str):
                turns.append(ChatMessage(role="user", content=message.content))
            elif isinstance(message, AIMessage) and isinstance(message.content, str):
                turns.append(ChatMessage(role="assistant", content=message.content))
            else:
                raise TypeError("Vimo received an unsupported conversation message")
        async for delta in stream_text(self._provider, turns, self._client):
            if isinstance(delta, ThinkingDelta):
                message = AIMessageChunk(
                    content=[{"type": "reasoning", "reasoning": str(delta)}]
                )
            else:
                message = AIMessageChunk(content=[{"type": "text", "text": delta}])
            yield ChatGenerationChunk(message=message)
