import uuid
from datetime import UTC, datetime
from decimal import Decimal
from itertools import pairwise
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, model_validator


class TimeInterval(BaseModel):
    start: AwareDatetime
    end: AwareDatetime


class ContributionSubmission(BaseModel, str_strip_whitespace=True):
    version: int = Field(ge=1)
    description: str = Field(min_length=1, max_length=2000)
    intervals: list[TimeInterval] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_intervals(self):
        items = sorted(self.intervals, key=lambda item: item.start)
        if any(
            item.start >= item.end or item.end > datetime.now(UTC) for item in items
        ):
            raise ValueError("Enter time ranges that have already ended.")
        if any(left.end > right.start for left, right in pairwise(items)):
            raise ValueError("Contribution time ranges must not overlap.")
        self.intervals = [
            TimeInterval(start=item.start.astimezone(UTC), end=item.end.astimezone(UTC))
            for item in items
        ]
        return self


class ContributionReview(BaseModel, str_strip_whitespace=True):
    version: int = Field(ge=1)
    decision: Literal["VERIFIED", "REJECTED", "CHANGES_REQUESTED"]
    feedback: str = Field(default="", max_length=2000)


class ContributorAssignment(BaseModel, str_strip_whitespace=True):
    user_id: uuid.UUID
    manages_event: bool | None = None


ContributionStatus = Literal[
    "ASSIGNED", "PENDING", "VERIFIED", "REJECTED", "CHANGES_REQUESTED"
]


class ContributionContent(BaseModel):
    status: ContributionStatus
    description: str | None
    feedback: str | None
    intervals: list[TimeInterval]


class ContributionHistory(ContributionContent):
    created_at: AwareDatetime
    actor_user_id: uuid.UUID
    version: int


class ContributionRead(ContributionContent):
    contribution_type: Literal["COORDINATOR_CONTRIBUTION"] = "COORDINATOR_CONTRIBUTION"
    event_id: uuid.UUID
    event_title: str
    manages_event: bool = False
    automatic_hours: Decimal | None = None
    event_ended: bool
    event_cancelled: bool
    user_id: uuid.UUID
    name: str
    version: int
    hours: Decimal
    history: list[ContributionHistory]


class ContributionPage(BaseModel):
    items: list[ContributionRead]
    has_next: bool


class ContributionReceipt(BaseModel):
    id: uuid.UUID
    version: int
