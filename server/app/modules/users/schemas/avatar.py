import uuid

from pydantic import BaseModel, ConfigDict


class AvatarUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_id: uuid.UUID


class AvatarRead(BaseModel):
    avatar_file_id: uuid.UUID | None = None
