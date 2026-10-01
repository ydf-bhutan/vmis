import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RoleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=100, pattern=r"^[A-Za-z][A-Za-z0-9_]*$")
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    permission_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Role name cannot be blank")
        return value

    @field_validator("permission_ids")
    @classmethod
    def unique_permissions(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Permission IDs must be unique")
        return value


class RoleUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    permission_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Role name cannot be blank")
        return value

    @field_validator("permission_ids")
    @classmethod
    def unique_permissions(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Permission IDs must be unique")
        return value


class RoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
    is_system_role: bool
    is_active: bool
    permissions: list[str]
