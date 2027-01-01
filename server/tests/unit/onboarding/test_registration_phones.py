import uuid

import pytest
from pydantic import TypeAdapter, ValidationError

from app.modules.organizations.schemas.registration import (
    OrganizationRequestCreate,
    OrganizationRequestUpdate,
)
from app.modules.portfolios.schemas.portfolio import PortfolioPersonalUpdate
from app.modules.users.schemas import VolunteerRegister
from app.modules.volunteers.schemas.consent import ConsentCreate, ConsentUpdate
from app.modules.volunteers.schemas.profile import PersonalProfileUpdate
from app.shared.phone import RegistrationPhone


@pytest.mark.parametrize(
    "value,expected",
    [
        ("17123456", "+97517123456"),
        ("+975 17 123 456", "+97517123456"),
        ("+91 98765 43210", "+919876543210"),
        ("+44 (20) 7946-0018", "+442079460018"),
        ("+1 416 555 0123", "+14165550123"),
    ],
)
def test_valid_registration_phones_normalize_to_e164(value, expected):
    assert TypeAdapter(RegistrationPhone).validate_python(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "+97511111111",
        "+9751712345",
        "+975171234567",
        "+6512345678",
        "123",
        "",
        "+99917123456",
        "+97517123456 ext 1",
        "Call +97517123456",
        "+975+17123456",
        "+" + "1" * 31,
    ],
)
def test_invalid_country_patterns_lengths_and_extensions_are_rejected(value):
    with pytest.raises(ValidationError):
        TypeAdapter(RegistrationPhone).validate_python(value)


@pytest.mark.parametrize(
    "model,field,required",
    [
        (
            VolunteerRegister,
            "phone",
            {
                "email": "person@example.com",
                "username": "test-person",
                "password": "synthetic-password-123",
                "first_name": "Test",
            },
        ),
        (PersonalProfileUpdate, "phone", {}),
        (PortfolioPersonalUpdate, "phone", {}),
        (
            OrganizationRequestCreate,
            "phone",
            {
                "organization_name": "Synthetic organization",
                "registration_status": "NOT_REGISTERED",
                "organization_type_id": uuid.uuid4(),
                "location_id": uuid.uuid4(),
            },
        ),
        (OrganizationRequestUpdate, "phone", {}),
        (
            ConsentCreate,
            "guardian_phone",
            {
                "guardian_name": "Synthetic guardian",
                "guardian_relationship": "Parent",
                "document_file_id": uuid.uuid4(),
            },
        ),
        (ConsentUpdate, "guardian_phone", {}),
    ],
)
def test_registration_write_schemas_enforce_validation_and_normalization(
    model, field, required
):
    with pytest.raises(ValidationError):
        model.model_validate({**required, field: "+97511111111"})
    parsed = model.model_validate({**required, field: "+975 17 123 456"})
    assert getattr(parsed, field) == "+97517123456"


def test_optional_fields_and_patch_null_semantics_are_preserved():
    assert PersonalProfileUpdate(phone=None).phone is None
    assert OrganizationRequestUpdate(phone=None).phone is None
    assert "phone" not in PersonalProfileUpdate().model_fields_set
    with pytest.raises(ValidationError):
        ConsentUpdate(guardian_phone=None)
