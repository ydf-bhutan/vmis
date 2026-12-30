from typing import Literal

from app.shared.workflow_schemas import Input


class RegistrationOptions(Input):
    allow_public_registration: bool
    consent_policy: Literal["ALL", "UNDER_AGE", "NONE"]
    consent_age_threshold: int
    allow_independent_volunteers: bool
    membership_requires_verification: bool
    coordinator_documents_required: bool
    coordinator_email_verification_required: bool
    area_can_review_organizations: bool
