import re
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RoleCreate(BaseModel):
    code: str = Field(default="", max_length=100)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1500)
    permission_ids: list[uuid.UUID] = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Role name cannot be blank")
        return value

    @model_validator(mode="after")
    def generate_machine_code(self) -> "RoleCreate":
        source = self.code.strip() or self.name
        code = re.sub(r"[^A-Za-z0-9]+", "_", source).strip("_").upper()
        if len(code) < 2 or len(code) > 100 or not code[0].isalpha():
            raise ValueError(
                "Role code must resolve to 2-100 characters and start with a letter"
            )
        self.code = code
        return self

    @field_validator("permission_ids")
    @classmethod
    def unique_permissions(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Permission IDs must be unique")
        return value


class RoleUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1500)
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
    assigned_user_count: int
    permissions: list[str]
    # Granted permissions that this role cannot lose.
    required_permissions: list[str] = Field(default_factory=list)


class RoleStatusUpdate(BaseModel):
    is_active: bool


class RolePermissionsUpdate(BaseModel):
    permission_ids: list[uuid.UUID]

    @field_validator("permission_ids")
    @classmethod
    def unique_permissions(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Permission IDs must be unique")
        return value
