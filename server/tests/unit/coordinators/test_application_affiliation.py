import uuid

import pytest
from pydantic import ValidationError

from app.modules.coordinators.schemas import CoordinatorApplicationCreate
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


def test_application_letter_is_required_but_psea_is_optional():
    values = {
        "application_type": "ORGANIZATION",
        "organization_id": uuid.uuid4(),
        "reason": "Help",
        "supporting_file_id": uuid.uuid4(),
    }
    values.pop("supporting_file_id")
    with pytest.raises(ValidationError):
        CoordinatorApplicationCreate(**values)
    values["supporting_file_id"] = uuid.uuid4()
    assert CoordinatorApplicationCreate(**values).psea_certificate_file_id is None
