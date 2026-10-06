import uuid
from decimal import Decimal
from typing import Annotated, ClassVar

from pydantic import BaseModel, Field, StringConstraints

from app.modules.locations.schemas.common import Input, Name200, Read, UpdateInput
from app.modules.locations.schemas.country import CountryResponse

LocationCode = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Latitude = Annotated[
    Decimal, Field(ge=-90, le=90, decimal_places=6, allow_inf_nan=False)
]
Longitude = Annotated[
    Decimal, Field(ge=-180, le=180, decimal_places=6, allow_inf_nan=False)
]


class LocationCreate(Input):
    country_id: uuid.UUID
    location_type_id: uuid.UUID
    parent_id: uuid.UUID | None = None
    name: Name200
    local_name: Name200 | None = None
    code: LocationCode | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    sort_order: int = Field(default=0, ge=-2147483648, le=2147483647)
    is_active: bool = True


class LocationUpdate(UpdateInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset(
        {"local_name", "code", "latitude", "longitude"}
    )

    location_type_id: uuid.UUID | None = None
    name: Name200 | None = None
    local_name: Name200 | None = None
    code: LocationCode | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    sort_order: int | None = Field(default=None, ge=-2147483648, le=2147483647)


class LocationMove(Input):
    parent_id: uuid.UUID | None


class LocationResponse(Read):
    country_id: uuid.UUID
    location_type_id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    local_name: str | None
    code: str | None
    latitude: Decimal | None
    longitude: Decimal | None
    sort_order: int
    is_active: bool


class LocationSummary(BaseModel):
    model_config = {"from_attributes": True}
    id: uuid.UUID
    country_id: uuid.UUID
    location_type_id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    code: str | None
    is_active: bool


class LocationTreeNode(LocationSummary):
    children: list["LocationTreeNode"] = Field(default_factory=list)


class LocationPathResponse(BaseModel):
    country: CountryResponse
    locations: list[LocationSummary]
