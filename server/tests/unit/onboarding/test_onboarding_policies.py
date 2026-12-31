from datetime import date

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.modules.coordinators.schemas.application import CoordinatorApplicationCreate
from app.modules.organizations.schemas.organization import OrganizationUpdate
from app.modules.organizations.schemas.registration import OrganizationRequestCreate
from app.modules.volunteers.schemas.consent import ConsentCreate
from app.modules.volunteers.schemas.profile import PersonalProfileUpdate
from app.modules.volunteers.services.eligibility import age_on, requires_consent


def settings(**kwargs):
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
        **kwargs,
    )


@pytest.mark.parametrize(
    "today,expected",
    [(date(2026, 10, 6), 17), (date(2026, 10, 7), 18), (date(2026, 10, 8), 18)],
)
def test_age_considers_birth_month_and_day(today, expected):
    assert age_on(date(2008, 10, 7), today) == expected


@pytest.mark.parametrize(
    "policy,age,expected",
    [
        ("ALL", 40, True),
        ("UNDER_AGE", 17, True),
        ("UNDER_AGE", 18, False),
        ("UNDER_AGE", None, True),
        ("NONE", 10, False),
    ],
)
def test_consent_policy_is_explicit_configurable(policy, age, expected):
    assert requires_consent(settings(onboarding_consent_policy=policy), age) == expected


@pytest.mark.parametrize(
    "payload",
    [
        {"application_type": "ORGANIZATION", "reason": "test"},
        {"application_type": "ADMINISTRATIVE_AREA", "reason": "test"},
        {
            "application_type": "ADMINISTRATIVE_AREA",
            "administrative_area_id": "11111111-1111-4111-8111-111111111111",
            "organization_id": "22222222-2222-4222-8222-222222222222",
            "reason": "test",
        },
        {
            "application_type": "ORGANIZATION",
            "organization_id": "11111111-1111-4111-8111-111111111111",
            "organization_registration_request_id": "22222222-2222-4222-8222-222222222222",
            "reason": "test",
        },
    ],
)
def test_application_target_shape_validated(payload):
    with pytest.raises(ValidationError):
        CoordinatorApplicationCreate(**payload)


def test_client_cannot_patch_workflow_status_or_approval_metadata():
    with pytest.raises(ValidationError):
        OrganizationUpdate(status="ACTIVE")
    with pytest.raises(ValidationError):
        OrganizationRequestCreate(
            organization_name="Test",
            organization_type_id="11111111-1111-4111-8111-111111111111",
            reviewed_by_user_id="11111111-1111-4111-8111-111111111111",
        )
    with pytest.raises(ValidationError):
        ConsentCreate(
            guardian_name="Test",
            guardian_relationship="Parent",
            guardian_phone="123",
            document_file_id="11111111-1111-4111-8111-111111111111",
            status="VERIFIED",
        )


def test_explicit_null_required_profile_field_rejected():
    with pytest.raises(ValidationError):
        PersonalProfileUpdate(first_name=None)


def test_production_never_exposes_email_debug_tokens():
    with pytest.raises(ValidationError):
        settings(app_env="production", email_verification_debug_tokens=True)
