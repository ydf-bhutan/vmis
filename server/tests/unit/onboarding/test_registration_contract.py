import pytest
from pydantic import ValidationError

from app.modules.users.schemas.volunteer import VolunteerRegister
from app.modules.volunteers.schemas.profile import BasicAccountRegister


@pytest.mark.parametrize("schema", [VolunteerRegister, BasicAccountRegister])
@pytest.mark.parametrize("field", ["mode", "account_mode", "existing_account"])
def test_public_registration_rejects_existing_account_modes(schema, field):
    with pytest.raises(ValidationError) as error:
        schema.model_validate(
            {
                "email": "new@example.test",
                "first_name": "New",
                "password": "long-synthetic-passphrase",
                field: "existing",
            }
        )
    assert any(
        item["loc"] == (field,) and item["type"] == "extra_forbidden"
        for item in error.value.errors()
    )
