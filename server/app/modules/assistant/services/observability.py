"""Development-only Langfuse tracing for Vimo, with export-time secret masking."""

import hashlib
import hmac
import json
import logging
import re
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, suppress
from contextvars import ContextVar
from typing import Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from langfuse import Langfuse, propagate_attributes
from langfuse.langchain import CallbackHandler
from langfuse.types import MaskOtelSpansParams, MaskOtelSpansResult, OtelSpanPatch
from pydantic import SecretStr

from app.core.config import Settings

logger = logging.getLogger("uvicorn.error")
_active: ContextVar[Langfuse | None] = ContextVar("vimo_langfuse", default=None)
_callback: ContextVar[CallbackHandler | None] = ContextVar(
    "vimo_langfuse_callback", default=None
)
_SENSITIVE_FIELD = re.compile(
    r"(?i)(?:authorization|cookie|password|passwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|signature|credential)"
)
_TOKEN = re.compile(
    r"(?i)\b(?:bearer\s+\S+|(?:sk|pk)-[a-z0-9_-]{12,}|eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+)"
)
_VALUE = re.compile(
    r"""(?i)(["']?(?:password|passwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|cookie)["']?\s*(?:=|:|\bis\b)\s*)(?:"[^"]*"|'[^']*'|[^\s,;}]+)"""
)
_URL = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)


def _clean_text(value: str, secrets: tuple[str, ...]) -> str:
    if value[:1] in ("{", "["):
        try:
            decoded = json.loads(value)
            return json.dumps(_clean_value(decoded, secrets), ensure_ascii=False)
        except (ValueError, TypeError, RecursionError):
            pass
    for secret in secrets:
        value = value.replace(secret, "[REDACTED]")
    value = _TOKEN.sub("[REDACTED]", value)
    value = _VALUE.sub(r"\1[REDACTED]", value)

    def clean_url(match: re.Match[str]) -> str:
        url = match.group(0)
        return (
            "[REDACTED SIGNED URL]"
            if re.search(r"(?i)(?:signature|credential|token|x-amz-|x-goog-)", url)
            else url
        )

    return _URL.sub(clean_url, value)


def _clean_value(value: Any, secrets: tuple[str, ...]) -> Any:
    if isinstance(value, dict):
        return {
            key: "[REDACTED]"
            if _SENSITIVE_FIELD.search(str(key))
            else _clean_value(item, secrets)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_clean_value(item, secrets) for item in value]
    if isinstance(value, str):
        return _clean_text(value, secrets)
    return value


def make_mask(secrets: tuple[str, ...]):
    def mask(*, params: MaskOtelSpansParams) -> MaskOtelSpansResult:
        patches = {}
        for identifier, span in params.spans.items():
            replacements: dict[str, Any] = {}
            for key, value in span.attributes.items():
                if _SENSITIVE_FIELD.search(key) and not key.startswith(
                    "langfuse.observation"
                ):
                    replacements[key] = "[REDACTED]"
                elif isinstance(value, str):
                    cleaned = _clean_text(value, secrets)
                    if cleaned != value:
                        replacements[key] = cleaned
                elif isinstance(value, (list, tuple)) and all(
                    isinstance(item, str) for item in value
                ):
                    cleaned_items = [_clean_text(item, secrets) for item in value]
                    if list(value) != cleaned_items:
                        replacements[key] = cleaned_items
            if replacements:
                patches[identifier] = OtelSpanPatch(set_attributes=replacements)
        return MaskOtelSpansResult(span_patches=patches)

    return mask


def _pseudonym(settings: Settings, *parts: str) -> str:
    return hmac.new(
        settings.jwt_secret_key.encode(), "\0".join(parts).encode(), hashlib.sha256
    ).hexdigest()


class VimoObservability:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client: Langfuse | None = None
        self.public_key: str | None = None
        if not (settings.langfuse_enabled or settings.langfuse_shortlist_enabled):
            return
        if settings.app_env != "development" and not (
            settings.app_env == "production" and settings.langfuse_shortlist_enabled
        ):
            logger.warning("vimo_langfuse_disabled_outside_development")
            return
        public, secret = settings.langfuse_public_key, settings.langfuse_secret_key
        try:
            url = urlsplit(settings.langfuse_base_url)
        except ValueError:
            logger.warning("vimo_langfuse_configuration_invalid")
            return
        if (
            not public
            or not secret
            or url.scheme != "https"
            or url.hostname
            not in {
                "cloud.langfuse.com",
                "us.cloud.langfuse.com",
                "jp.cloud.langfuse.com",
            }
            or url.username
            or url.password
            or url.query
            or url.fragment
            or url.path not in ("", "/")
        ):
            logger.warning("vimo_langfuse_configuration_invalid")
            return
        sensitive = []
        for name in type(settings).model_fields:
            value = getattr(settings, name)
            if isinstance(value, SecretStr) and len(value.get_secret_value()) >= 8:
                sensitive.append(value.get_secret_value())
        sensitive.extend([settings.jwt_secret_key, settings.database_url])
        try:
            self.client = Langfuse(
                public_key=public.get_secret_value(),
                secret_key=secret.get_secret_value(),
                base_url=settings.langfuse_base_url,
                environment="development",
                mask_otel_spans=make_mask(tuple(sensitive)),
                flush_interval=2,
                timeout=5,
            )
            self.public_key = public.get_secret_value()
        except Exception:  # noqa: BLE001 - tracing never prevents assistant use.
            logger.warning("vimo_langfuse_initialization_failed")

    @contextmanager
    def turn(
        self,
        user_id: UUID,
        session_id: UUID | None,
        message: str,
        provider: str,
        model: str,
        *,
        name: str = "vimo-chat",
    ) -> Iterator[tuple[Any, CallbackHandler] | None]:
        allowed = (
            (
                self.settings.langfuse_shortlist_enabled
                or (
                    self.settings.app_env == "development"
                    and self.settings.langfuse_enabled
                )
            )
            if name.startswith("vimo-shortlist-")
            else (
                self.settings.app_env == "development"
                and self.settings.langfuse_enabled
            )
        )
        if not allowed or self.client is None or self.public_key is None:
            yield None
            return
        manager = None
        span = None
        attrs = None
        token = None
        callback_token = None
        try:
            handler = CallbackHandler(public_key=self.public_key)
            manager = self.client.start_as_current_observation(
                name=name,
                as_type="agent",
                input=message,
                metadata={"provider": provider, "model": model},
            )
            span = manager.__enter__()
            attrs = propagate_attributes(
                trace_name=name,
                user_id=_pseudonym(self.settings, "user", str(user_id)),
                session_id=_pseudonym(
                    self.settings, "session", str(user_id), str(session_id)
                )
                if session_id
                else None,
                tags=["vimo", self.settings.app_env],
            )
            attrs.__enter__()
            token = _active.set(self.client)
            callback_token = _callback.set(handler)
        except Exception:  # noqa: BLE001
            logger.warning("vimo_langfuse_trace_setup_failed")
            if attrs is not None:
                with suppress(Exception):
                    attrs.__exit__(None, None, None)
            if manager is not None and span is not None:
                with suppress(Exception):
                    manager.__exit__(None, None, None)
            yield None
            return
        try:
            yield span, handler
        except Exception:
            if name.startswith("vimo-shortlist-"):
                update(span, level="ERROR", status_message="Shortlist action failed")
            raise
        finally:
            if token is not None:
                _active.reset(token)
            if callback_token is not None:
                _callback.reset(callback_token)
            with suppress(Exception):
                attrs.__exit__(None, None, None)
            with suppress(Exception):
                manager.__exit__(None, None, None)

    def close(self) -> None:
        if self.client is not None:
            self.client.shutdown()


def callback() -> CallbackHandler | None:
    return _callback.get()


def tool_parent_run_id() -> UUID | None:
    if _callback.get() is None:
        return None
    try:
        from langgraph.config import get_config

        return getattr(get_config().get("callbacks"), "parent_run_id", None)
    except Exception:  # noqa: BLE001 - instrumentation cannot break a tool call.
        return None


@contextmanager
def retrieval(
    query: str, *, semantic_requested: bool, parent_run_id: UUID | None = None
) -> Iterator[Any | None]:
    client = _active.get()
    if client is None:
        yield None
        return
    manager = None
    span = None
    try:
        # The LangChain callback exposes no public run-to-observation lookup.
        # The locked SDK's mapping lets the retrieval span use the tool parent;
        # if it changes, tracing falls back to the enclosing agent span.
        handler = _callback.get()
        parent = handler._runs.get(parent_run_id) if handler and parent_run_id else None
        manager = (parent or client).start_as_current_observation(
            name="platform-guide-retrieval",
            as_type="retriever",
            input=query,
            metadata={"semantic_requested": semantic_requested},
        )
        span = manager.__enter__()
    except Exception:  # noqa: BLE001
        yield None
        return
    try:
        yield span
    finally:
        with suppress(Exception):
            manager.__exit__(None, None, None)


def update(span: Any | None, **kwargs: Any) -> None:
    if span is not None:
        with suppress(Exception):
            span.update(**kwargs)


@contextmanager
def shortlist_step(
    name: str,
    kind: Literal["tool", "generation"],
    *,
    model: str | None = None,
    metadata: dict[str, str] | None = None,
) -> Iterator[Any | None]:
    """Record only explicitly supplied operational fields."""
    client = _active.get()
    if client is None:
        yield None
        return
    try:
        manager: AbstractContextManager[Any]
        if kind == "generation":
            manager = client.start_as_current_observation(
                name=name, as_type="generation", model=model, metadata=metadata
            )
        else:
            manager = client.start_as_current_observation(
                name=name, as_type="tool", metadata=metadata
            )
        span = manager.__enter__()
    except Exception:  # noqa: BLE001 - tracing is best effort.
        yield None
        return
    try:
        yield span
    except Exception:
        update(span, level="ERROR", status_message="Shortlist step failed")
        raise
    finally:
        with suppress(Exception):
            manager.__exit__(None, None, None)
