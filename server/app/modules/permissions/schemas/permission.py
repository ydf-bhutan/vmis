import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PermissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
    category: str
    module: str
    is_active: bool
    updated_at: datetime
    created_at: datetime
