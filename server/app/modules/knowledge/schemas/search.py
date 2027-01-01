import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

Question = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=500)
]


class QuestionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Question


class SectionFound(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    title: str
    headings: list[str]
    content: str
    page_start: int | None
    page_end: int | None


class GuideFound(BaseModel):
    id: str
    title: str
    content: str


class QuestionResult(BaseModel):
    sections: list[SectionFound]
    guides: list[GuideFound]
    # False when search by meaning was not available, so results may be weaker.
    by_meaning: bool
