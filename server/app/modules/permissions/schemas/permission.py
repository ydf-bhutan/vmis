import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.permissions.catalog import (
    DEFINITIONS,
    PERMISSION_GROUPS,
    PERMISSION_ORDER,
    capabilities_for,
)


class PermissionCapability(BaseModel):
    id: str
    name: str
    description: str
    codes: list[str]
    risk: str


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
    module_name: str = ""
    risk: str = "standard"
    sort_order: int = 0
    capabilities: list[PermissionCapability] = Field(default_factory=list)

    @model_validator(mode="after")
    def use_reviewed_metadata(self) -> "PermissionRead":
        definition = DEFINITIONS.get(self.code)
        if definition:
            self.name = definition["name"]
            self.description = definition["description"]
            self.category = definition["category"]
            self.module = definition["module"]
            self.module_name = definition["module_name"]
            self.risk = definition["risk"]
            self.is_active = self.is_active and definition["active"]
            self.capabilities = [
                PermissionCapability(**item) for item in capabilities_for(self.code)
            ]
        # Assignable permissions share codes with some operations above. Their own
        # labels win, and also replace older labels stored by existing installations.
        group = PERMISSION_GROUPS.get(self.code)
        if group:
            self.name = group.name
            self.description = group.description
            self.category = group.category
            self.risk = "sensitive" if group.sensitive else "standard"
            self.sort_order = PERMISSION_ORDER[self.code]
        return self
