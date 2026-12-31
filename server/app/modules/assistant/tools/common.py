"""Shared plumbing for Vimo tools: safe execution, projection and formatting."""

import asyncio
import json
import logging
import re
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.modules.assistant.agent.context import AgentContext, ToolError
from app.modules.assistant.providers import ProviderConfig

logger = logging.getLogger("uvicorn.error")
TOOL_TIMEOUT_SECONDS = 15
BUSINESS_TIMEZONE = "Asia/Thimphu"
_INTERNAL_PATH = re.compile(r"^/dashboard(?:/[\w-]+)*(?:\?[\w=&%.-]*)?$")


def http_message(exc: HTTPException) -> str:
    """Turn a domain error into guidance the model can relay without guessing."""
    if exc.status_code == 401:
        return "The user's session has expired. Ask them to sign in again."
    if exc.status_code in {403, 404}:
        return (
            "That record is unavailable to this account, or it does not exist. "
            "Do not guess its details."
        )
    if isinstance(exc.detail, str) and exc.status_code in {400, 409, 422}:
        return f"VMIS could not complete this lookup: {exc.detail}"
    return "VMIS could not complete this lookup. Do not invent results."


def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, default=_default, separators=(",", ":"))


def _default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    raise TypeError(f"Unsupported tool output: {type(value).__name__}")


def vimo_tool(
    context: AgentContext,
    *,
    name: str,
    description: str,
    args_schema: type[BaseModel],
    run: Callable[..., Awaitable[Any]],
    seconds: float = TOOL_TIMEOUT_SECONDS,
) -> BaseTool:
    """Wrap a coroutine with the call budget, a timeout and sanitized failures."""

    async def guarded(**arguments: Any) -> str:
        try:
            context.count_tool_call()
            async with asyncio.timeout(seconds):
                result = await run(**arguments)
        except ToolError as exc:
            return str(exc)
        except HTTPException as exc:
            return http_message(exc)
        except ValidationError:
            return "The lookup arguments were invalid. Correct them or ask the user."
        except (SQLAlchemyError, TimeoutError) as exc:
            # The class name only: messages can carry SQL parameters or record text.
            logger.warning(
                "vimo_tool_unavailable tool=%s error=%s", name, type(exc).__name__
            )
            return "This VMIS information is temporarily unavailable. Do not guess."
        text = result if isinstance(result, str) else to_json(result)
        context.returned.append(text)
        return text

    return StructuredTool.from_function(
        coroutine=guarded,
        name=name,
        description=description,
        args_schema=args_schema,
    )


def clip(text: str | None, size: int) -> str | None:
    if text is None:
        return None
    text = " ".join(text.split())
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


def local_time(value: datetime | None, timezone_name: str | None = None) -> str | None:
    """A readable local time, so the model never converts time zones itself."""
    if value is None:
        return None
    try:
        zone = ZoneInfo(timezone_name or BUSINESS_TIMEZONE)
    except ZoneInfoNotFoundError:
        zone = ZoneInfo(BUSINESS_TIMEZONE)
    local = value.astimezone(zone)
    return f"{local:%a %d %b %Y, %H:%M} ({zone.key})"


def link(label: str, href: str) -> dict[str, str]:
    return {"label": label, "href": href}


def internal_path(value: str | None) -> str | None:
    """Keep only same-site dashboard paths; drop anything else a record stores."""
    if value and _INTERNAL_PATH.fullmatch(value):
        return value
    return None


def allows_private_excerpts(config: ProviderConfig) -> bool:
    """Free-text answers from other people stay on a loopback Ollama model."""
    return config.provider == "ollama" and urlsplit(config.url).hostname in {
        "127.0.0.1",
        "::1",
    }
