from typing import Annotated, ClassVar

from pydantic import StringConstraints

from app.modules.locations.schemas.common import (
    Input,
    Name255,
    Read,
    UpdateInput,
)

OfficialName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]


class CountryCreate(Input):
    name: Name255
    official_name: OfficialName | None = None
    structured_locations_enabled: bool = False
    is_active: bool = True


class CountryUpdate(UpdateInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({"official_name"})

    name: Name255 | None = None
    official_name: OfficialName | None = None
    structured_locations_enabled: bool | None = None


class CountryResponse(Read):
    is_bhutan: bool
    name: str
    official_name: str | None
    structured_locations_enabled: bool
    is_active: bool
