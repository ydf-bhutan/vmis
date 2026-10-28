import uuid
from datetime import datetime
from typing import Annotated, ClassVar, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    StringConstraints,
    model_validator,
)

from app.shared.catalog_limits import CATALOG_NAME_MAX_LENGTH


def uppercase(value: object) -> object:
    return value.strip().upper() if isinstance(value, str) else value


Name255 = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=CATALOG_NAME_MAX_LENGTH
    ),
]
Name200 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=1,
        max_length=50,
        pattern=r"^[A-Z][A-Z0-9_]*$",
    ),
    BeforeValidator(uppercase),
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class UpdateInput(Input):
    nullable_fields: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def reject_required_nulls(self) -> Self:
        for key in self.model_fields_set - self.nullable_fields:
            if getattr(self, key) is None:
                raise ValueError(f"{key} cannot be null")
        return self


class Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
