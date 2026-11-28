from typing import Annotated, ClassVar

from pydantic import Field, StringConstraints

from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)
from app.shared.workflow_schemas import Input, PatchInput, Read


class QualificationCreate(Input):
    name: Annotated[
        str, StringConstraints(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
    ]
    description: str | None = Field(None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH)


class QualificationUpdate(PatchInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({"description"})
    name: (
        Annotated[
            str, StringConstraints(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
        ]
        | None
    ) = None
    description: str | None = Field(None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH)


class QualificationRead(Read):
    name: str
    description: str | None
    is_active: bool
