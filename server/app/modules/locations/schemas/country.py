from typing import Annotated, ClassVar

from pydantic import BeforeValidator, StringConstraints

from app.modules.locations.schemas.common import (
    Input,
    Name150,
    Read,
    UpdateInput,
    uppercase,
)

ISO2 = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        pattern=r"^[A-Z]{2}$",
        min_length=2,
        max_length=2,
    ),
    BeforeValidator(uppercase),
]
ISO3 = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        pattern=r"^[A-Z]{3}$",
        min_length=3,
        max_length=3,
    ),
    BeforeValidator(uppercase),
]
NumericCode = Annotated[
    str, StringConstraints(pattern=r"^[0-9]{3}$", min_length=3, max_length=3)
]
OfficialName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]


class CountryCreate(Input):
    iso2: ISO2
    iso3: ISO3
    numeric_code: NumericCode | None = None
    name: Name150
    official_name: OfficialName | None = None
    structured_locations_enabled: bool = False
    is_active: bool = True


class CountryUpdate(UpdateInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset(
        {"numeric_code", "official_name"}
    )

    iso2: ISO2 | None = None
    iso3: ISO3 | None = None
    numeric_code: NumericCode | None = None
    name: Name150 | None = None
    official_name: OfficialName | None = None
    structured_locations_enabled: bool | None = None


class CountryResponse(Read):
    iso2: str
    iso3: str
    numeric_code: str | None
    name: str
    official_name: str | None
    structured_locations_enabled: bool
    is_active: bool
