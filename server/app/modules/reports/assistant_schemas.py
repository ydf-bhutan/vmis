"""Typed report context shared by chat requests and the model's read tool."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Dataset = Literal["activity", "yvia", "upshift", "work_plan"]
EventStatus = Literal[
    "DRAFT",
    "PENDING_APPROVAL",
    "OPEN",
    "REJECTED",
    "COMPLETED",
    "CANCELLED",
    "ARCHIVED",
]
CatalogName = Annotated[str, Field(min_length=2, max_length=120)]
ReportYear = Annotated[int, Field(ge=2000, le=2100)]


class Window(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date_from: date
    date_to: date

    @model_validator(mode="after")
    def bounded(self):
        if (
            not 1900 <= self.date_from.year <= self.date_to.year <= 2100
            or not 0 <= (self.date_to - self.date_from).days < 366
        ):
            raise ValueError("Choose a reporting period of up to 366 days.")
        return self


class ReportContext(Window):
    dataset: Dataset = "activity"
    organization_id: UUID | None = None
    dzongkhag_id: UUID | None = None
    event_type_id: UUID | None = None
    event_status: EventStatus | None = None
    year: ReportYear | None = None


class ReportQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    dataset: Dataset
    window: Window | None = None
    compare_with: Window | None = None
    year: ReportYear | None = None
    organization: CatalogName | None = None
    dzongkhag: CatalogName | None = None
    event_type: CatalogName | None = None
    event_status: EventStatus | None = None
    all_organizations: bool = False
    include_records: bool = False
    check_unusual: bool = False
