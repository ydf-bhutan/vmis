import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditIdentity(BaseModel):
    id: uuid.UUID | None
    name: str
    email: str | None


class AuditLogRead(BaseModel):
    id: uuid.UUID
    created_at: datetime
    action: str
    entity_type: str
    entity_id: uuid.UUID
    actor: AuditIdentity
    target: AuditIdentity
    changes: dict[str, Any]
