import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.modules.volunteers.models.application import ApplicationStatus
from app.modules.volunteers.schemas.directory import VolunteerEligibility
from app.shared.workflow_schemas import Input


class Decision(Input):
    model_config = ConfigDict(extra="forbid")
    status: Literal["APPROVED", "REJECTED"]
    expected_profile_updated_at: AwareDatetime | None
    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("comment")
    @classmethod
    def trim_comment(cls, value: str | None) -> str | None:
        return (value.strip() or None) if value is not None else None

    @model_validator(mode="after")
    def require_rejection_reason(self):
        if self.status == "REJECTED" and not self.comment:
            raise ValueError("A reason is required to reject an application")
        return self


class ApplicationSummary(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    email: str
    status: ApplicationStatus
    submitted_at: datetime


class ApplicationDetail(ApplicationSummary):
    reviewed_at: datetime | None
    review_comment: str | None
    profile_updated_at: datetime | None
    account_role: str | None
    eligibility: VolunteerEligibility
