"""Small provider adapters. Provider URLs are operator-controlled, never chat input."""

import json
from collections.abc import AsyncGenerator, AsyncIterator, Callable
from contextlib import aclosing
from dataclasses import dataclass, field
from urllib.parse import quote, urlsplit

import httpx

from app.core.config import Settings
from app.modules.assistant.schemas.assistant import ChatMessage, Provider
from app.modules.assistant.services.spending import KnownUnsent, budgeted

SYSTEM = (
    "You are Vimo, a helpful assistant for the Volunteer Management Information System. "
    "Answer clearly and acknowledge uncertainty. You do not have access to VMIS records, "
    "tools, files or live account information. Never claim to have read records or made changes. "
    "Do not invent VMIS features or policies; acknowledge when information is not available. "
    "Format responses in readable Markdown when useful, using headings, lists, tables and fenced "
    "code blocks as appropriate. Use plain text for simple replies. Do not use raw HTML."
)


@dataclass(frozen=True)
class ProviderConfig:
    provider: Provider
    model: str
    url: str
    key: str | None = field(repr=False)


class ProviderError(Exception):
    """A sanitized provider failure safe to show to callers."""


class ThinkingDelta(str):
    """Provider-supplied reasoning text, separate from the final answer."""


def resolve_provider(
    settings: Settings, provider: Provider, model: str, saved_key: str | None = None
) -> ProviderConfig:
    key_field = getattr(settings, f"vimo_{provider}_api_key", None)
    key = saved_key or (key_field.get_secret_value().strip() if key_field else None)
    if provider == "ollama":
        url = settings.vimo_ollama_base_url
    elif provider == "compatible":
        url = settings.vimo_compatible_base_url or ""
    else:
        url = {
            "openai": "https://api.openai.com/v1",
            "anthropic": "https://api.anthropic.com/v1",
            "gemini": "https://generativelanguage.googleapis.com/v1beta",
            "openrouter": "https://openrouter.ai/api/v1",
            "groq": "https://api.groq.com/openai/v1",
        }[provider]
    try:
        parts = urlsplit(url)
    except ValueError:
        raise ProviderError(
            "The provider endpoint is not configured correctly."
        ) from None
    if (
        not parts.hostname
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
        or parts.scheme not in {"http", "https"}
    ):
        raise ProviderError("The provider endpoint is not configured correctly.")
    # Plain HTTP is restricted to explicitly configured local Ollama/compatible
    # services. Remote endpoints, including private deployment URLs, require TLS.
    if parts.scheme == "http" and (
        provider not in {"ollama", "compatible"}
        or parts.hostname not in {"localhost", "127.0.0.1", "::1"}
    ):
        raise ProviderError("The provider endpoint must use HTTPS.")
    if provider != "ollama" and not key:
        raise ProviderError("The provider API key is not configured in Vimo settings.")
    return ProviderConfig(provider, model, url.rstrip("/"), key)


async def _sse_data(response: httpx.Response) -> AsyncIterator[str]:
    data: list[str] = []
    async for line in response.aiter_lines():
        if len(line) > 262144:
            raise ProviderError("The provider returned an invalid response.")
        if not line:
            if data:
                yield "\n".join(data)
                data.clear()
        elif line.startswith("data:"):
            data.append(line[5:].lstrip())
            if sum(map(len, data)) > 262144:
                raise ProviderError("The provider returned an invalid response.")
    if data:
        yield "\n".join(data)


async def _gemini_error(response: httpx.Response) -> str:
    """Classify known Google errors without exposing the upstream response body."""
    body = bytearray()
    async for chunk in response.aiter_bytes():
        body.extend(chunk)
        if len(body) > 16384:
            break
    try:
        error = json.loads(body).get("error", {}) if len(body) <= 16384 else {}
        message = error.get("message", "")
        details = error.get("details", [])
        reasons = {
            item.get("reason")
            for item in details
            if isinstance(item, dict) and isinstance(item.get("reason"), str)
        }
        if (
            response.status_code == 403
            and isinstance(message, str)
            and "free tier is not available for this project" in message.lower()
            and "billing" in message.lower()
        ):
            return "Google says the Gemini API free tier is unavailable for this project. Set up billing for the project in Google AI Studio to use Gemini."
        if "API_KEY_INVALID" in reasons or "API_KEY_EXPIRED" in reasons:
            return "Google rejected the Gemini API key as invalid or expired. Check the key in Vimo settings."
    except (ValueError, TypeError, AttributeError):
        pass
    if response.status_code == 401:
        return "Google could not authenticate the Gemini API key (401). Check the key in Vimo settings."
    if response.status_code == 403:
        return "Google denied Gemini access (403). Check the project permissions, billing and eligibility in Google AI Studio."
    return "Google rejected the Gemini request (400). Check the model and its configuration."


async def stream_text(
    config: ProviderConfig,
    messages: list[ChatMessage],
    client: httpx.AsyncClient,
    *,
    system: str = SYSTEM,
    json_schema: dict[str, object] | None = None,
    on_usage: Callable[[dict[str, int]], None] | None = None,
) -> AsyncGenerator[str, None]:
    try:
        async with budgeted(config) as billed:

            def record_usage(counts: dict[str, int]) -> None:
                billed.update(counts)
                if on_usage:
                    on_usage(counts)

            async with aclosing(
                _stream_text(
                    config,
                    messages,
                    client,
                    system=system,
                    json_schema=json_schema,
                    on_usage=record_usage if config.provider == "openai" else on_usage,
                )
            ) as stream:
                async for chunk in stream:
                    yield chunk
    except KnownUnsent:
        raise ProviderError(
            "The provider connection is busy. Please try again."
        ) from None


async def _stream_text(
    config: ProviderConfig,
    messages: list[ChatMessage],
    client: httpx.AsyncClient,
    *,
    system: str,
    json_schema: dict[str, object] | None,
    on_usage: Callable[[dict[str, int]], None] | None,
) -> AsyncGenerator[str, None]:
    """Yield text deltas; require a provider completion marker before success."""
    provider, base, key = config.provider, config.url, config.key
    plain = [{"role": m.role, "content": m.content} for m in messages]
    headers: dict[str, str] = {"Accept": "text/event-stream"}
    if provider == "openai":
        url = f"{base}/responses"
        headers["Authorization"] = f"Bearer {key}"
        payload = {
            "model": config.model,
            "instructions": system,
            "input": plain,
            "stream": True,
            "max_output_tokens": 2048,
        }
    elif provider == "anthropic":
        url = f"{base}/messages"
        headers.update({"x-api-key": key or "", "anthropic-version": "2023-06-01"})
        payload = {
            "model": config.model,
            "system": system,
            "messages": plain,
            "stream": True,
            "max_tokens": 2048,
        }
    elif provider == "gemini":
        url = f"{base}/models/{quote(config.model, safe='')}:streamGenerateContent?alt=sse"
        headers["x-goog-api-key"] = key or ""
        generation_config: dict = {"maxOutputTokens": 2048}
        if config.model.startswith(("gemini-2.5", "gemini-3")):
            generation_config["thinkingConfig"] = {"includeThoughts": True}
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "generationConfig": generation_config,
            "contents": [
                {
                    "role": "model" if m.role == "assistant" else "user",
                    "parts": [{"text": m.content}],
                }
                for m in messages
            ],
        }
    elif provider == "ollama":
        url = f"{base}/api/chat"
        payload = {
            "model": config.model,
            "messages": [{"role": "system", "content": system}, *plain],
            "stream": True,
            "options": {"num_predict": 2048},
        }
        if json_schema is not None:
            payload.update(
                format=json_schema,
                think=False,
                options={"num_predict": 256, "temperature": 0},
            )
    else:
        url = f"{base}/chat/completions"
        headers["Authorization"] = f"Bearer {key}"
        payload = {
            "model": config.model,
            "messages": [{"role": "system", "content": system}, *plain],
            "stream": True,
            "max_tokens": 2048,
        }

    complete = False
    try:
        async with client.stream(
            "POST", url, headers=headers, json=payload
        ) as response:
            if not 200 <= response.status_code < 300:
                if provider == "gemini" and response.status_code in {400, 401, 403}:
                    raise ProviderError(await _gemini_error(response))
                if response.status_code in {401, 403}:
                    raise ProviderError(
                        "The provider rejected its credentials or permissions."
                    )
                if response.status_code == 404:
                    raise ProviderError(
                        "The provider or model was not found. Check Vimo settings."
                    )
                if response.status_code == 429:
                    raise ProviderError(
                        "The provider is rate limiting requests. Try again later."
                    )
                raise ProviderError(
                    "The provider could not process the request. Check its configuration and try again."
                )
            lines = (
                response.aiter_lines() if provider == "ollama" else _sse_data(response)
            )
            async for raw in lines:
                if not raw:
                    continue
                if len(raw) > 262144:
                    raise ProviderError("The provider returned an invalid response.")
                if raw == "[DONE]":
                    complete = True
                    break
                item = json.loads(raw)
                if (
                    not isinstance(item, dict)
                    or item.get("error")
                    or item.get("type")
                    in {"error", "response.failed", "response.incomplete"}
                ):
                    raise ProviderError("The provider could not complete the response.")
                text = ""
                thinking = ""
                if on_usage is not None:
                    usage = item.get("usage") or {}
                    if provider == "openai":
                        usage = (item.get("response") or {}).get("usage") or {}
                    elif (
                        provider == "anthropic" and item.get("type") == "message_start"
                    ):
                        usage = (item.get("message") or {}).get("usage") or {}
                    fields = {
                        "openai": ("input_tokens", "output_tokens"),
                        "anthropic": ("input_tokens", "output_tokens"),
                        "gemini": ("promptTokenCount", "candidatesTokenCount"),
                        "ollama": ("prompt_eval_count", "eval_count"),
                    }
                    if provider == "gemini":
                        usage = item.get("usageMetadata") or {}
                    elif provider == "ollama":
                        usage = item
                    counts = {
                        label: usage[key]
                        for label, key in zip(
                            ("input", "output"),
                            fields.get(
                                provider, ("prompt_tokens", "completion_tokens")
                            ),
                            strict=True,
                        )
                        if isinstance(usage, dict)
                        and type(usage.get(key)) is int
                        and usage[key] >= 0
                    }
                    if counts:
                        on_usage(counts)
                if provider == "openai":
                    if item.get("type") in {
                        "response.output_text.delta",
                        "response.refusal.delta",
                    }:
                        text = item.get("delta", "")
                    elif item.get("type") == "response.reasoning_summary_text.delta":
                        thinking = item.get("delta", "")
                    complete = item.get("type") == "response.completed"
                elif provider == "anthropic":
                    delta = item.get("delta") or {}
                    if (
                        item.get("type") == "content_block_delta"
                        and delta.get("type") == "text_delta"
                    ):
                        text = delta.get("text", "")
                    elif (
                        item.get("type") == "content_block_delta"
                        and delta.get("type") == "thinking_delta"
                    ):
                        thinking = delta.get("thinking", "")
                    complete = item.get("type") == "message_stop"
                elif provider == "gemini":
                    candidates = item.get("candidates") or []
                    if candidates:
                        candidate = candidates[0]
                        thinking = "".join(
                            part.get("text", "")
                            for part in candidate.get("content", {}).get("parts", [])
                            if part.get("thought")
                        )
                        text = "".join(
                            part.get("text", "")
                            for part in candidate.get("content", {}).get("parts", [])
                            if not part.get("thought")
                        )
                        reason = candidate.get("finishReason")
                        if reason and reason not in {"STOP", "MAX_TOKENS"}:
                            raise ProviderError(
                                "The provider could not complete the response."
                            )
                        complete = bool(reason)
                elif provider == "ollama":
                    text = (item.get("message") or {}).get("content", "")
                    thinking = (item.get("message") or {}).get("thinking", "")
                    complete = item.get("done") is True
                else:
                    choices = item.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta") or {}
                        thinking = (
                            delta.get("reasoning")
                            or delta.get("reasoning_content")
                            or ""
                        )
                        text = delta.get("content") or delta.get("refusal") or ""
                        complete = choices[0].get("finish_reason") is not None
                if isinstance(thinking, str) and thinking:
                    yield ThinkingDelta(thinking)
                if isinstance(text, str) and text:
                    yield text
                if complete:
                    break
    except httpx.PoolTimeout as exc:
        raise KnownUnsent from exc
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ProviderError(
            "The provider connection failed. Please try again."
        ) from exc
    if not complete:
        raise ProviderError("The response was interrupted. Please try again.")
