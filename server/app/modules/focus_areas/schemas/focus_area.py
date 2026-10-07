import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class FocusAreaCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None


class FocusAreaUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None


class FocusAreaRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True,
    }
