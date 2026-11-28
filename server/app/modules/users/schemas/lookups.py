import uuid

from pydantic import BaseModel, ConfigDict


class LookupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class ChildLookupRead(LookupRead):
    parent_id: uuid.UUID


class UserOption(LookupRead):
    avatar_file_id: uuid.UUID | None = None


class AssignableRoleRead(LookupRead):
    is_active: bool
