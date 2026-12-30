import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from app.shared.workflow_schemas import ActionRead, Input, PatchInput, Read, RelatedRead


class CoordinatorApplicationCreate(Input):
    draft_id: uuid.UUID | None = None
    draft_version: int | None = Field(None, ge=1)
    application_type: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"]
    organization_id: uuid.UUID | None = None
    organization_registration_request_id: uuid.UUID | None = None
    administrative_area_id: uuid.UUID | None = None
    designation: str | None = Field(None, min_length=1, max_length=255)
    organization_affiliation_confirmed: bool | None = None
    reason: Annotated[str, StringConstraints(min_length=1, max_length=4000)]
    supporting_file_id: uuid.UUID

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
        if (
            self.application_type != "ORGANIZATION"
            and self.organization_affiliation_confirmed is not None
        ):
            raise ValueError(
                "Organization affiliation applies only to organization applications"
            )
        return self


class CoordinatorApplicationUpdate(PatchInput):
    nullable_fields = frozenset(
        {
            "designation",
            "organization_affiliation_confirmed",
        }
    )
    designation: str | None = Field(None, min_length=1, max_length=255)
    organization_affiliation_confirmed: bool | None = None
    reason: Annotated[str, StringConstraints(min_length=1, max_length=4000)] | None = (
        None
    )
    supporting_file_id: uuid.UUID | None = None


class CoordinatorPseaSubmission(Input):
    psea_certificate_file_id: uuid.UUID


PseaStatus = Literal["PENDING", "APPROVED", "REVISION_REQUIRED", "REJECTED"]


class CoordinatorPseaReview(Input):
    version: int = Field(ge=1)
    comment: str | None = Field(default=None, max_length=2000)


class CoordinatorApplicationSummary(Input):
    id: uuid.UUID
    application_type: str
    status: str
    submitted_at: datetime
    has_psea_certificate: bool
    psea_status: PseaStatus | None


class CoordinatorApplicationResponse(RelatedRead, Read):
    applicant_user_id: uuid.UUID | None
    application_type: str
    organization_id: uuid.UUID | None
    organization_registration_request_id: uuid.UUID | None
    administrative_area_id: uuid.UUID | None
    designation: str | None
    organization_affiliation_confirmed: bool | None
    reason: str
    supporting_file_id: uuid.UUID
    psea_certificate_file_id: uuid.UUID | None
    psea_status: PseaStatus | None
    psea_review_comment: str | None
    psea_version: int
    status: str
    submitted_at: datetime
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    review_comment: str | None
    actions: list[ActionRead] = Field(default_factory=list)


class AssignmentRecord(Read):
    user_id: uuid.UUID | None
    organization_id: uuid.UUID | None = None
    administrative_area_id: uuid.UUID | None = None
    started_at: datetime
    ended_at: datetime | None
    is_active: bool
    assigned_by_user_id: uuid.UUID | None
    source_application_id: uuid.UUID | None
    source: str


class AssignmentResponse(RelatedRead, AssignmentRecord):
    pass


class ReplacementAssignment(Input):
    user_id: uuid.UUID


class CoordinatorDirectoryAssignment(Input):
    id: uuid.UUID
    assignment_type: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"]
    target_name: str
    started_at: datetime
    ended_at: datetime | None


class CoordinatorSummary(Input):
    account_status: str | None = None
    full_name: str | None = None
    avatar_file_id: uuid.UUID | None = None
    verified_volunteer_hours: Decimal | None = None
    verified_coordinator_hours: Decimal | None = None
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    username: str


class CoordinatorDirectoryEntry(CoordinatorSummary):
    assignments: list[CoordinatorDirectoryAssignment] = Field(default_factory=list)


class CoordinatorDetail(Input):
    user: CoordinatorSummary
    roles: list[str]
    organization_assignments: list[AssignmentResponse]
    administrative_area_assignments: list[AssignmentResponse]


class ScopedClusterCoordinator(Input):
    id: uuid.UUID
    full_name: str
    organization_name: str
    started_at: datetime
    verified_volunteer_hours: Decimal | None = None
    verified_coordinator_hours: Decimal | None = None
