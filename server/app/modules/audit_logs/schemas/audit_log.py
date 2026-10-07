import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditLogRead(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_name: str | None
    action: str
    module: str
    target_type: str | None
    target_id: str | None
    status: str
    before_data: dict[str, Any] | None
    after_data: dict[str, Any] | None
    metadata: dict[str, Any] | None
    occurred_at: datetime
