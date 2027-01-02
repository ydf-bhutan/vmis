import uuid
from datetime import datetime

from pydantic import Field

from app.modules.coordinators.schemas.application import CoordinatorApplicationResponse
from app.modules.volunteers.schemas.directory import VolunteerEligibility
from app.shared.workflow_schemas import Input


class EmailVerificationResponse(Input):
    verification_id: uuid.UUID | None = None
    expires_at: datetime | None = None
    email_verified: bool = False
    sign_in_required: bool = False
    delivery_status: str = "QUEUED"
    resend_available_at: datetime | None = None


class EmailVerificationConfirm(Input):
    verification_id: uuid.UUID
    code: str = Field(pattern=r"^[0-9]{6}$")


class OnboardingStatus(Input):
    account: dict[str, bool]
    profile: dict[str, bool]
    volunteer: VolunteerEligibility
    coordinator_applications: list[CoordinatorApplicationResponse]
