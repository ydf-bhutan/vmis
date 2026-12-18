from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

# ``expired`` and ``interrupted`` are derived on read from pending or executing rows.
ActionStatus = Literal[
    "pending",
    "executing",
    "completed",
    "failed",
    "cancelled",
    "expired",
    "interrupted",
]


class ActionDetail(BaseModel):
    label: str
    value: str


class ActionResult(BaseModel):
    message: str
    href: str | None = None
    link_label: str | None = None


class ActionRead(BaseModel):
    id: UUID
    kind: str
    title: str
    summary: str
    confirm_label: str
    details: list[ActionDetail]
    status: ActionStatus
    expires_at: datetime
    result: ActionResult | None = None
