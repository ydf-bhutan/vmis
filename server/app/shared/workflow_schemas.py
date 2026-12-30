import uuid
from datetime import datetime
from typing import Annotated, ClassVar, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name255 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]
Text2000 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PatchInput(Input):
    nullable_fields: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def required_fields_cannot_be_null(self) -> Self:
        for name in self.model_fields_set - self.nullable_fields:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    original_filename: str
    mime_type: str
    size_bytes: int | None


class RelatedRead(BaseModel):
    """Filled only on staff reads, by `users.services.related.with_related`."""

    people: dict[uuid.UUID, str] = Field(default_factory=dict)
    documents: dict[uuid.UUID, DocumentSummary] = Field(default_factory=dict)


class Review(Input):
    comment: Text2000 | None = None


class RequiredReview(Input):
    comment: Text2000


class ActionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    action: str
    actor_user_id: uuid.UUID | None
    comment: str | None
    created_at: datetime
