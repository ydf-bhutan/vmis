import uuid

import pytest
from pydantic import ValidationError

from app.modules.coordinators.schemas.application import CoordinatorApplicationCreate
from app.modules.coordinators.schemas.drafts import CoordinatorDraftFields


def test_organization_affiliation_is_optional_and_saved_in_drafts():
    target = uuid.uuid4()
    application = CoordinatorApplicationCreate(
        application_type="ORGANIZATION",
        organization_id=target,
        reason="Help",
        supporting_file_id=uuid.uuid4(),
    )
    assert application.organization_affiliation_confirmed is None
    assert CoordinatorDraftFields(
        organizationAffiliationConfirmed=True
    ).organizationAffiliationConfirmed


def test_affiliation_is_only_valid_for_organization_applications():
    with pytest.raises(ValidationError):
        CoordinatorApplicationCreate(
            application_type="ADMINISTRATIVE_AREA",
            administrative_area_id=uuid.uuid4(),
            reason="Help",
            supporting_file_id=uuid.uuid4(),
            organization_affiliation_confirmed=True,
        )


@pytest.mark.parametrize("change", ["missing_letter", "early_psea"])
def test_application_requires_the_letter_and_rejects_early_psea(change):
    values = {
        "application_type": "ORGANIZATION",
        "organization_id": uuid.uuid4(),
        "reason": "Help",
        "supporting_file_id": uuid.uuid4(),
    }
    if change == "missing_letter":
        values.pop("supporting_file_id")
    else:
        values["psea_certificate_file_id"] = uuid.uuid4()
    with pytest.raises(ValidationError):
        CoordinatorApplicationCreate(**values)
