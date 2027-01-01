"""Construct tool-capable LangChain integrations with scoped credentials."""

import httpx
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_openrouter import ChatOpenRouter
from pydantic import SecretStr

from app.modules.assistant.providers import ProviderConfig

# Thinking counts towards these limits. With too little room a model that thinks for
# long returns no answer at all.
THINKING_OUTPUT_TOKENS = 8192
LOCAL_OUTPUT_TOKENS = 4096


class VimoOllama(ChatOllama):
    """ChatOllama with the one sampling option it does not pass on."""

    presence_penalty: float | None = None

    def _chat_params(self, messages, stop=None, **kwargs):
        params = super()._chat_params(messages, stop, **kwargs)
        if self.presence_penalty is not None:
            params["options"]["presence_penalty"] = self.presence_penalty
        return params


def build_model(config: ProviderConfig, client: httpx.AsyncClient) -> BaseChatModel:
    key = SecretStr(config.key or "")
    if config.provider == "gemini":
        return ChatGoogleGenerativeAI(
            model=config.model,
            api_key=key,
            vertexai=False,
            max_output_tokens=2048,
            max_retries=0,
            timeout=90,
            include_thoughts=config.model.startswith(("gemini-2.5", "gemini-3")),
            client_args={"trust_env": False, "follow_redirects": False},
            cache=False,
        )
    if config.provider == "anthropic":
        import anthropic
        import httpx2

        chat = ChatAnthropic(
            model_name=config.model,
            api_key=key,
            max_tokens_to_sample=2048,
            stop=None,
            max_retries=0,
            timeout=90,
            cache=False,
        )
        chat.__dict__["_async_client"] = anthropic.AsyncAnthropic(
            api_key=config.key,
            http_client=httpx2.AsyncClient(follow_redirects=False, trust_env=False),
            max_retries=0,
            timeout=90,
        )
        return chat
    if config.provider == "ollama":
        thinks = config.model.lower().split(":", 1)[0] == "qwen3.5"
        return VimoOllama(
            model=config.model,
            base_url=config.url,
            num_predict=LOCAL_OUTPUT_TOKENS,
            reasoning=True if thinks else None,
            # Its precise settings. The defaults avoid words that were already used,
            # which drops items from lists and changes names and figures.
            temperature=0.6 if thinks else None,
            presence_penalty=0 if thinks else None,
            client_kwargs={
                "timeout": 90,
                "follow_redirects": False,
                "trust_env": False,
            },
            cache=False,
        )
    if config.provider == "groq":
        return ChatGroq(
            model=config.model,
            api_key=key,
            http_async_client=client,
            max_tokens=THINKING_OUTPUT_TOKENS,
            max_retries=0,
            timeout=90,
            cache=False,
        )
    if config.provider == "openrouter":
        import openrouter

        sdk = openrouter.OpenRouter(
            api_key=config.key, server_url=config.url, async_client=client
        )
        return ChatOpenRouter(
            model=config.model,
            api_key=key,
            client=sdk,
            max_tokens=THINKING_OUTPUT_TOKENS,
            max_retries=0,
            cache=False,
        )
    return ChatOpenAI(
        model=config.model,
        api_key=key,
        base_url=config.url,
        http_async_client=client,
        max_completion_tokens=2048,
        max_retries=0,
        timeout=90,
        use_responses_api=config.provider == "openai",
        cache=False,
    )


def without_reasoning(model: BaseChatModel) -> BaseChatModel:
    """Spend a short background call's output limit on the answer, not on thinking."""
    if isinstance(model, ChatOllama) and model.reasoning:
        model.reasoning = False
    return model


def for_short_step(model: BaseChatModel) -> BaseChatModel:
    """For steps that pick or copy: no long thinking, and the same result every time."""
    model = without_reasoning(model)
    if isinstance(model, VimoOllama):
        model.temperature = 0
        model.presence_penalty = 0
    elif isinstance(model, ChatOpenRouter):
        # Some models refuse to turn thinking off, so ask for little of it.
        model.reasoning = {"effort": "low"}
        model.temperature = 0
    return model


async def close_model(model: BaseChatModel) -> None:
    # These integrations construct per-request SDK clients; their asynchronous
    # HTTP transports must be closed after completion or cancellation.
    if isinstance(model, ChatOllama):
        await model._async_client._client.aclose()
        model._client._client.close()
    elif isinstance(model, ChatAnthropic):
        await model._async_client.close()
    elif isinstance(model, ChatGoogleGenerativeAI) and model.client is not None:
        await model.client.aio.aclose()
        model.client.close()
