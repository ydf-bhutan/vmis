"""Typed report context shared by chat requests and the model's read tool."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

Dataset = Literal["activity", "yvia", "upshift", "work_plan"]
EventStatus = Literal[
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
    date_from: date = Field(description="Inclusive start, YYYY-MM-DD.")
    date_to: date = Field(description="Inclusive end, YYYY-MM-DD.")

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
    window: Window | SkipJsonSchema[None] = Field(
        default=None,
        description="Requested date period. For a month use its first and last calendar dates. Omit only to use the current context.",
    )
    compare_with: Window | SkipJsonSchema[None] = Field(
        default=None,
        description="Second date period. Supply it in the same call as the main window.",
    )
    year: ReportYear | None = Field(
        default=None, description="Calendar year for work_plan only."
    )
    organization: CatalogName | None = None
    dzongkhag: CatalogName | None = None
    event_type: CatalogName | None = None
    event_status: EventStatus | None = None
    all_organizations: bool = False
    include_records: bool = Field(
        default=False,
        description="Leave false for counts, totals and comparisons. Set true only for record details, outcomes, turnout by event or evidence gaps.",
    )
    check_unusual: bool = False
