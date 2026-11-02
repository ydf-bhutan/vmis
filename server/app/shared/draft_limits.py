"""Keep private draft JSON within the database's bounded storage contract."""

import json
from typing import Any

from fastapi import HTTPException

DRAFT_MAX_BYTES = 128 * 1024


def validate_draft_size(values: dict[str, Any]) -> None:
    pending: list[Any] = [values]
    while pending:
        value = pending.pop()
        if isinstance(value, str) and "\x00" in value:
            raise HTTPException(422, "Draft text must not contain null characters")
        if isinstance(value, dict):
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)
    # PostgreSQL jsonb::text uses these separators; key ordering does not affect size.
    try:
        size = len(json.dumps(values, ensure_ascii=False).encode("utf-8"))
    except UnicodeEncodeError:
        raise HTTPException(422, "Use valid Unicode text in the draft") from None
    if size > DRAFT_MAX_BYTES:
        raise HTTPException(
            422,
            "This draft is too large. Shorten the longer descriptions before saving.",
        )
