import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.organizations.schemas.membership import OwnMembershipResponse
from app.modules.volunteers.schemas.consent import ReviewApplicant
from app.shared.review_text import OptionalRichReview, RichReview
from app.shared.workflow_schemas import ActionRead, Input


class MembershipActionRead(ActionRead):
    comment_html: str | None = None


class OwnOrganizationEntry(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    logo_file_id: uuid.UUID | None = None
    membership: OwnMembershipResponse | None
    coordinator: bool
    can_manage: bool


class OwnCoordinatorArea(BaseModel):
    id: uuid.UUID
    name: str


class MembershipVersion(Input):
    version: int = Field(ge=1)


class MembershipDecision(OptionalRichReview):
    version: int = Field(ge=1)


class MembershipReason(RichReview):
    version: int = Field(ge=1)


class MembershipSummary(OwnMembershipResponse):
    avatar_file_id: uuid.UUID | None = None
    applicant_name: str
    applicant_email: str | None


class MembershipConsentSummary(BaseModel):
    """Read-only consent context; history and decisions belong to consent review."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    guardian_name: str
    guardian_relationship: str
    submitted_at: datetime
    reviewed_at: datetime | None


class MembershipReviewDetail(MembershipSummary):
    application_message_html: str | None = None
    applicant: ReviewApplicant | None
    consent: MembershipConsentSummary | None
    consent_required: bool
    can_review: bool
    can_remove: bool = False
    actions: list[MembershipActionRead] = Field(default_factory=list)


class OwnerMembershipDetail(OwnMembershipResponse):
    application_message_html: str | None = None
    actions: list[MembershipActionRead] = Field(default_factory=list)
