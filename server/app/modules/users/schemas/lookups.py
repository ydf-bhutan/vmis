import uuid

from pydantic import BaseModel, ConfigDict


class LookupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class PersonOption(LookupRead):
    avatar_file_id: uuid.UUID | None = None


class AssignableRoleRead(LookupRead):
    is_active: bool
