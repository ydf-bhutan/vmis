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
    version: int = Field(ge=0)


class ReviewPolicyRead(ReviewPolicyUpdate):
    allow_manual_coordinator_assignment: bool
    updated_at: datetime | None = None
