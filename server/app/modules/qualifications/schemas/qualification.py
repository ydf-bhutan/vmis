from typing import Annotated, ClassVar

from pydantic import Field, StringConstraints

from app.shared.workflow_schemas import Input, PatchInput, Read


class QualificationCreate(Input):
    name: Annotated[str, StringConstraints(min_length=1, max_length=255)]
    description: str | None = Field(None, max_length=2000)


class QualificationUpdate(PatchInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({"description"})
    name: Annotated[str, StringConstraints(min_length=1, max_length=255)] | None = None
    description: str | None = Field(None, max_length=2000)


class QualificationRead(Read):
    name: str
    description: str | None
    is_active: bool
