import uuid
from datetime import datetime

from pydantic import Field

from app.modules.coordinators.schemas import CoordinatorApplicationResponse
from app.modules.volunteers.schemas import VolunteerEligibility
from app.shared.workflow_schemas import Input


class EmailVerificationResponse(Input):
    verification_id: uuid.UUID | None = None
    expires_at: datetime | None = None
    email_verified: bool = False
    delivery_status: str = "QUEUED"
    development_token: str | None = None


class EmailVerificationConfirm(Input):
    verification_id: uuid.UUID
    token: str = Field(min_length=32, max_length=128)


class OnboardingStatus(Input):
    account: dict[str, bool]
    profile: dict[str, bool]
    volunteer: VolunteerEligibility
    coordinator_applications: list[CoordinatorApplicationResponse]
