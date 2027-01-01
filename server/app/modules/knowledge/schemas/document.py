import re
import uuid
from datetime import date, datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.modules.knowledge.constants import (
    MAX_ARTICLE_CHARACTERS,
    MAX_CORRECTION_CHARACTERS,
    Category,
    Kind,
    ListStatus,
    VersionStatus,
)

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)
]
# Characters that have no meaning in text. PostgreSQL refuses the first one.
CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffe\uffff]")


def _without_controls(value: str) -> str:
    return CONTROLS.sub("", value.replace("\r\n", "\n").replace("\r", "\n"))


ArticleText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=20, max_length=MAX_ARTICLE_CHARACTERS
    ),
    AfterValidator(_without_controls),
]
CorrectedText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=20, max_length=MAX_CORRECTION_CHARACTERS
    ),
    AfterValidator(_without_controls),
]


class Audience(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_all: bool = True
    role_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def one_audience(self) -> Self:
        if self.access_all and self.role_ids:
            raise ValueError("Everyone cannot be combined with individual roles")
        if not self.access_all and not self.role_ids:
            raise ValueError("Choose at least one role")
        if len(set(self.role_ids)) != len(self.role_ids):
            raise ValueError("Choose each role once")
        return self


class DocumentUpdate(Audience):
    title: Title
    category: Category
    review_date: date | None = None


class VersionCreate(BaseModel):
    """Either an uploaded file or article text."""

    model_config = ConfigDict(extra="forbid")

    file_id: uuid.UUID | None = None
    content: ArticleText | None = None
    # The newest version the person was looking at; refuses to overwrite a later one.
    expected_version_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def one_source(self) -> Self:
        if (self.file_id is None) == (self.content is None):
            raise ValueError("Send either a file or article text")
        return self


class CorrectionCreate(BaseModel):
    """Corrected text of a file."""

    model_config = ConfigDict(extra="forbid")

    content: CorrectedText
    # The newest version the person was looking at, as in VersionCreate.
    expected_version_id: uuid.UUID


class DocumentCreate(DocumentUpdate):
    file_id: uuid.UUID | None = None
    content: ArticleText | None = None

    @model_validator(mode="after")
    def one_source(self) -> Self:
        if (self.file_id is None) == (self.content is None):
            raise ValueError("Send either a file or article text")
        return self


class PublishInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_id: uuid.UUID


class RoleRead(BaseModel):
    id: uuid.UUID
    name: str


class Warning(BaseModel):
    code: str
    pages: list[int] = Field(default_factory=list)


class VersionRead(BaseModel):
    id: uuid.UUID
    number: int
    status: VersionStatus
    error_code: str | None
    warnings: list[Warning]
    # A person corrected the text. The file below is the one it was read from.
    corrected: bool
    page_count: int | None
    file_name: str | None
    file_size: int | None
    created_by_name: str | None
    created_at: datetime
    processed_at: datetime | None


class DocumentSummary(BaseModel):
    id: uuid.UUID
    title: str
    category: Category
    kind: Kind
    status: ListStatus
    access_all: bool
    roles: list[RoleRead]
    review_date: date | None
    published_version_id: uuid.UUID | None
    published_at: datetime | None
    latest_version: VersionRead
    updated_at: datetime


class DocumentRead(DocumentSummary):
    created_by_name: str | None
    created_at: datetime
    versions: list[VersionRead]


class SectionRead(BaseModel):
    id: uuid.UUID
    position: int
    headings: list[str]
    content: str
    page_start: int | None
    page_end: int | None


class VersionText(BaseModel):
    """Markdown that can be changed and saved again."""

    version_id: uuid.UUID
    content: str


class Choice(BaseModel):
    value: str
    label: str


class UploadLimits(BaseModel):
    purpose: str
    max_size_bytes: int
    mime_types: list[str]


class KnowledgeOptions(BaseModel):
    categories: list[Choice]
    roles: list[RoleRead]
    upload: UploadLimits
