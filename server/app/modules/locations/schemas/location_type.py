import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.locations.schemas.common import Code, Input, Read, UpdateInput
from app.modules.locations.schemas.country import CountryResponse
from app.shared.catalog_limits import CATALOG_NAME_MAX_LENGTH

Category = Literal["ADMINISTRATIVE", "ELECTORAL", "URBAN", "LOCALITY", "OTHER"]
TypeName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=CATALOG_NAME_MAX_LENGTH
    ),
]


class LocationTypeCreate(Input):
    country_id: uuid.UUID
    code: Code
    name: TypeName
    category: Category
    level_order: int = Field(ge=1, le=32767)
    is_required: bool = False
    is_active: bool = True
    sort_order: int = Field(default=0, ge=-2147483648, le=2147483647)


class LocationTypeUpdate(UpdateInput):
    code: Code | None = None
    name: TypeName | None = None
    category: Category | None = None
    level_order: int | None = Field(default=None, ge=1, le=32767)
    is_required: bool | None = None
    sort_order: int | None = Field(default=None, ge=-2147483648, le=2147483647)


class LocationTypeResponse(Read):
    country_id: uuid.UUID
    code: str
    name: str
    category: Category
    level_order: int
    is_required: bool
    is_active: bool
    sort_order: int


class ParentRuleCreate(Input):
    parent_type_id: uuid.UUID
    child_type_id: uuid.UUID


class ParentRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    parent_type_id: uuid.UUID
    child_type_id: uuid.UUID
    created_at: datetime


class CountryHierarchy(BaseModel):
    country: CountryResponse
    types: list[LocationTypeResponse]
    parent_rules: list[ParentRuleResponse]
