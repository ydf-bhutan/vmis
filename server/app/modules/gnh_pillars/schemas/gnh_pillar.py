import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class GNHPillarCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None


class GNHPillarUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )
    description: str | None = None


class GNHPillarRead(BaseModel):
    id: uuid.UUID
    pillar_no: int
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True,
    }
