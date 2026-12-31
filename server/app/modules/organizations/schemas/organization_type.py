from typing import Annotated, ClassVar

from pydantic import Field, StringConstraints

from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)
from app.shared.workflow_schemas import Input, PatchInput, Read


class OrganizationTypeCreate(Input):
    code: Annotated[
        str,
        StringConstraints(
            to_upper=True,
            pattern=r"^[A-Za-z][A-Za-z0-9_]*$",
            min_length=1,
            max_length=50,
        ),
    ]
    name: Annotated[
        str, StringConstraints(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
    ]
    description: str | None = Field(None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH)


class OrganizationTypeUpdate(PatchInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({"description"})
    name: (
        Annotated[
            str, StringConstraints(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
        ]
        | None
    ) = None
    description: str | None = Field(None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH)


class OrganizationTypeResponse(Read):
    code: str
    name: str
    description: str | None
    is_active: bool
