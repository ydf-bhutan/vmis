import pytest
from pydantic import ValidationError

from app.modules.users.schemas.volunteer import VolunteerRegister
from app.modules.volunteers.schemas import BasicAccountRegister, PersonalProfileUpdate


def test_optional_name_limits_and_invalid_types_are_enforced():
    base = {
        "email": "names@example.com",
        "username": "names",
        "password": "long-names-password",
        "first_name": "Pema",
    }
    for model in (VolunteerRegister, BasicAccountRegister):
        for field in ("middle_name", "last_name"):
            for value in ("X" * 101, 123, ["Dorji"]):
                with pytest.raises(ValidationError):
                    model(**base, **{field: value})
    for field in ("middle_name", "last_name"):
        for value in ("X" * 101, 123, ["Dorji"]):
            with pytest.raises(ValidationError):
                PersonalProfileUpdate(**{field: value})
