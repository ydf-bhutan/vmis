import uuid
from decimal import Decimal
from typing import Literal

from app.modules.volunteers.schemas.profile import (
    PersonalProfileResponse,
    VolunteerProfileResponse,
)
from app.shared.workflow_schemas import Input


class VolunteerDirectoryEntry(Input):
    full_name: str | None = None
    avatar_file_id: uuid.UUID | None = None
    user_id: uuid.UUID
    username: str
    first_name: str | None
    last_name: str | None
    account_status: str
    verified_volunteer_hours: Decimal | None = None
    verified_coordinator_hours: Decimal | None = None
    organization_name: str | None = None
    location_name: str | None = None


class VolunteerDirectoryDetail(VolunteerDirectoryEntry):
    profile: PersonalProfileResponse | None
    volunteering: VolunteerProfileResponse | None
    eligibility: "VolunteerEligibility"


class VolunteerEligibility(Input):
    account_active: bool
    email_verified: bool
    volunteer_role: bool
    # VOLUNTEER: approved application; STAFF: a staff role that may take part.
    participation_basis: Literal["VOLUNTEER", "STAFF"] | None = None
    profile_complete: bool
    age: int | None
    organization_membership_status: str | None
    consent_required: bool
    consent_status: str | None
    eligible_for_participation: bool
    blocking_reasons: list[str]
    application_status: Literal["PENDING", "APPROVED", "REJECTED"] | None = None
    application_review_comment: str | None = None


VolunteerDirectoryDetail.model_rebuild()
