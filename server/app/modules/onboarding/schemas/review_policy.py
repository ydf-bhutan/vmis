from datetime import datetime
from typing import Literal

from pydantic import Field

from app.shared.workflow_schemas import Input


class ReviewPolicyValues(Input):
    review_destination: Literal["COORDINATOR", "ADMIN"]
    membership_requires_verification: bool
    consent_policy: Literal["ALL", "UNDER_AGE", "NONE"]
    consent_age_threshold: int = Field(ge=1, le=100)


class ReviewPolicyUpdate(ReviewPolicyValues):
    allow_manual_coordinator_assignment: bool | None = None
    allow_public_registration: bool | None = None
    allow_independent_volunteers: bool | None = None
    require_verified_email_for_applications: bool | None = None
    area_can_review_organizations: bool | None = None
    consent_fallback: Literal["ADMIN", "ADMIN_AND_AREA"] | None = None
    version: int = Field(ge=0)


class ReviewPolicyRead(ReviewPolicyUpdate):
    allow_manual_coordinator_assignment: bool
    allow_public_registration: bool
    allow_independent_volunteers: bool
    require_verified_email_for_applications: bool
    area_can_review_organizations: bool
    consent_fallback: Literal["ADMIN", "ADMIN_AND_AREA"]
    updated_at: datetime | None = None
