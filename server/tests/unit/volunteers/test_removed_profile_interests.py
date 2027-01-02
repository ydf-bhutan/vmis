import pytest
from pydantic import ValidationError

from app.modules.volunteers.schemas.profile import VolunteerProfileUpdate


def test_profile_update_rejects_removed_interests():
    with pytest.raises(ValidationError):
        VolunteerProfileUpdate.model_validate({"interests": ["Reading"]})


def test_profile_update_still_accepts_education():
    assert (
        VolunteerProfileUpdate(education_details="Community work").education_details
        == "Community work"
    )
