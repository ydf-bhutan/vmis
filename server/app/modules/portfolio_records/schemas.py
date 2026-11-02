import uuid
from datetime import date, datetime
from typing import Literal, Self

from pydantic import ConfigDict, Field, field_validator, model_validator

from app.shared.dates import business_today
from app.shared.review_text import RichReason
from app.shared.workflow_schemas import ActionRead, Input, Read

RecordKind = Literal["SKILL", "ACHIEVEMENT"]
RecordStatus = Literal[
    "PENDING", "REVISION_REQUIRED", "APPROVED", "PUBLISHED", "REJECTED", "WITHDRAWN"
]
ReviewDestination = Literal[
    "COORDINATOR", "ORGANIZATION_COORDINATOR", "AREA_COORDINATOR", "ADMIN"
]


class ReviewPolicyValues(Input):
    kind: RecordKind
    verification_required: bool = Field(strict=True)
    review_destination: ReviewDestination
    version: int = Field(ge=1, strict=True)


class ReviewPolicyRead(ReviewPolicyValues):
    model_config = ConfigDict(from_attributes=True)
    updated_at: datetime


class ReviewPolicies(Input):
    policies: list[ReviewPolicyRead]


class ReviewPoliciesUpdate(Input):
    policies: list[ReviewPolicyValues] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def all_record_kinds(self) -> Self:
        if {p.kind for p in self.policies} != {"SKILL", "ACHIEVEMENT"}:
            raise ValueError(
                "Include exactly one skills policy and one achievements policy"
            )
        return self


class CategoryInput(Input):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(None, max_length=1000)
    entry_limit: int = Field(3, ge=1, le=20, strict=True)
    is_active: bool = Field(True, strict=True)

    @field_validator("name", "description")
    @classmethod
    def valid_text(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("Enter text without null characters")
        return value


class CategoryRead(Read, CategoryInput):
    used: int = 0


class Submission(Input):
    kind: RecordKind
    skill_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=2000)
    issuer: str | None = Field(None, max_length=200)
    achieved_on: date | None = None
    document_file_id: uuid.UUID

    @field_validator("achieved_on")
    @classmethod
    def past_date(cls, value: date | None) -> date | None:
        if value and value > business_today():
            raise ValueError("The achievement date cannot be in the future")
        return value

    @field_validator("title", "description", "issuer")
    @classmethod
    def plain_text(cls, value: str | None) -> str | None:
        if value is not None and ("\x00" in value or not value.strip()):
            raise ValueError("Enter text without null characters")
        return value

    @model_validator(mode="after")
    def references(self) -> Self:
        if self.kind == "SKILL" and (not self.skill_id or self.category_id):
            raise ValueError("Choose one catalog skill")
        if self.kind == "ACHIEVEMENT" and (not self.category_id or self.skill_id):
            raise ValueError("Choose one achievement category")
        if self.kind == "ACHIEVEMENT" and (not self.issuer or not self.achieved_on):
            raise ValueError("Achievements require an issuer and achievement date")
        return self


class CreateSubmission(Submission):
    request_id: uuid.UUID


class ReviseSubmission(Submission):
    version: int = Field(ge=1, strict=True)


class VersionInput(Input):
    version: int = Field(ge=1, strict=True)


class Decision(VersionInput):
    action: Literal["approve", "request_revision", "reject"]
    comment: RichReason | None = None

    @model_validator(mode="after")
    def reason_required(self) -> Self:
        if self.action != "approve" and not self.comment:
            raise ValueError("A reason is required for requested changes or rejection")
        return self


class RecordRead(Read):
    verification_required: bool
    review_destination: ReviewDestination
    policy_version: int
    user_id: uuid.UUID
    kind: RecordKind
    skill_id: uuid.UUID | None
    category_id: uuid.UUID | None
    title: str
    description: str | None
    issuer: str | None
    achieved_on: date | None
    document_file_id: uuid.UUID
    status: RecordStatus
    version: int
    submitted_at: datetime
    reviewed_at: datetime | None
    review_comment: str | None
    review_comment_html: str | None
    applicant_name: str = ""
    applicant_email: str | None = None
    category_name: str | None = None
    skill_name: str | None = None
    document_name: str = "Evidence"
    can_review: bool = False
    actions: list["RecordActionRead"] = Field(default_factory=list)


class RecordActionRead(ActionRead):
    comment_html: str | None


class ApprovedRecord(Input):
    id: uuid.UUID
    kind: RecordKind
    title: str
    category_name: str | None = None
    issuer: str | None = None
    achieved_on: date | None = None
    is_verified: bool = True
