import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from app.shared.workflow_schemas import ActionRead, Input, PatchInput, Read


class CoordinatorApplicationCreate(Input):
    draft_id: uuid.UUID | None = None
    draft_version: int | None = Field(None, ge=1)
    application_type: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"]
    organization_id: uuid.UUID | None = None
    organization_registration_request_id: uuid.UUID | None = None
    administrative_area_id: uuid.UUID | None = None
    designation: str | None = Field(None, min_length=1, max_length=255)
    reason: Annotated[str, StringConstraints(min_length=1, max_length=4000)]
    experience: str | None = Field(None, max_length=4000)
    supporting_file_id: uuid.UUID | None = None
    psea_certificate_file_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def target_shape(self) -> Self:
        if (self.draft_id is None) != (self.draft_version is None):
            raise ValueError("Draft ID and version must be supplied together")
        if self.application_type == "ORGANIZATION":
            if self.administrative_area_id or bool(self.organization_id) == bool(
                self.organization_registration_request_id
            ):
                raise ValueError(
                    "Organization application requires exactly one organization or owned registration request"
                )
        elif (
            not self.administrative_area_id
            or self.organization_id
            or self.organization_registration_request_id
        ):
            raise ValueError(
                "Administrative-area application requires only its area target"
            )
        return self


class CoordinatorApplicationUpdate(PatchInput):
    nullable_fields = frozenset(
        {"designation", "experience", "supporting_file_id", "psea_certificate_file_id"}
    )
    designation: str | None = Field(None, min_length=1, max_length=255)
    reason: Annotated[str, StringConstraints(min_length=1, max_length=4000)] | None = (
        None
    )
    experience: str | None = Field(None, max_length=4000)
    supporting_file_id: uuid.UUID | None = None
    psea_certificate_file_id: uuid.UUID | None = None


class CoordinatorApplicationResponse(Read):
    applicant_user_id: uuid.UUID | None
    application_type: str
    organization_id: uuid.UUID | None
    organization_registration_request_id: uuid.UUID | None
    administrative_area_id: uuid.UUID | None
    designation: str | None
    reason: str
    experience: str | None
    supporting_file_id: uuid.UUID | None
    psea_certificate_file_id: uuid.UUID | None
    status: str
    submitted_at: datetime
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    review_comment: str | None
    actions: list[ActionRead] = Field(default_factory=list)


class AssignmentResponse(Read):
    user_id: uuid.UUID | None
    organization_id: uuid.UUID | None = None
    administrative_area_id: uuid.UUID | None = None
    started_at: datetime
    ended_at: datetime | None
    is_primary: bool
    is_active: bool
    assigned_by_user_id: uuid.UUID | None
    source_application_id: uuid.UUID | None
    source: str


class ManualAssignment(Input):
    is_primary: bool = True


class CoordinatorSummary(Input):
    avatar_file_id: uuid.UUID | None = None
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    username: str


class CoordinatorDetail(Input):
    user: CoordinatorSummary
    roles: list[str]
    organization_assignments: list[AssignmentResponse]
    administrative_area_assignments: list[AssignmentResponse]
