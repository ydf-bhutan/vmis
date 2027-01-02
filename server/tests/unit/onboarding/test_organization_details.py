import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.coordinators.schemas.drafts import CoordinatorDraftFields
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.routers import certificates
from app.modules.organizations.schemas.details import DETAIL_FIELDS
from app.modules.organizations.schemas.organization import (
    OrganizationCreate,
    OrganizationUpdate,
)
from app.modules.organizations.schemas.registration import OrganizationRequestCreate
from app.modules.organizations.services.details import (
    attach_certificate,
    validate_details,
)
from app.modules.portfolios.schemas.drafts import OrganizationDraftFields
from app.shared.draft_limits import validate_draft_size


@pytest.mark.parametrize("schema", [CoordinatorDraftFields, OrganizationDraftFields])
def test_legacy_draft_registration_number_is_accepted_but_not_saved(schema):
    draft = schema.model_validate(
        {"referenceNumber": "legacy", "organizationName": "Test"}
    )
    assert "referenceNumber" not in draft.model_dump()
    assert draft.organizationName == "Test"


def test_registration_number_is_not_an_organization_input():
    with pytest.raises(ValidationError):
        OrganizationCreate.model_validate(
            {
                "name": "Institution",
                "organization_type_id": uuid.uuid4(),
                "registration_status": "NOT_REGISTERED",
                "registration_number": "old-number",
            }
        )


def test_unicode_drafts_fit_the_expanded_bound_and_oversize_drafts_fail_cleanly():
    validate_draft_size(
        {"vision": "\U0001f331" * 10000, "mission": "\U0001f331" * 10000}
    )
    with pytest.raises(HTTPException) as error:
        validate_draft_size({"vision": "\U0001f331" * 40000})
    assert error.value.status_code == 422


def test_invalid_database_text_is_rejected_before_persistence():
    with pytest.raises(ValidationError):
        OrganizationUpdate(vision="Invalid\x00text")
    with pytest.raises(HTTPException) as error:
        validate_draft_size({"vision": "Invalid\x00text"})
    assert error.value.status_code == 422


@pytest.mark.parametrize("schema", [OrganizationCreate, OrganizationRequestCreate])
@pytest.mark.parametrize(
    "status,certificate,reason,valid",
    [
        ("REGISTERED", True, None, True),
        ("REGISTERED", False, None, False),
        ("REGISTERED", True, "Government", False),
        ("NOT_REGISTERED", False, None, True),
        ("NOT_REGISTERED", True, None, False),
        ("NOT_REGISTERED", False, "Government", False),
        ("EXEMPT", False, "Government public institution", True),
        ("EXEMPT", False, "  ", False),
        ("EXEMPT", True, "Government", False),
        (None, False, None, False),
    ],
)
def test_registration_declaration_and_evidence_must_agree(
    schema, status, certificate, reason, valid
):
    values = {
        "name"
        if schema is OrganizationCreate
        else "organization_name": "Synthetic institution",
        "organization_type_id": uuid.uuid4(),
        "location_id": uuid.uuid4(),
        "registration_status": status,
        "registration_certificate_file_id": uuid.uuid4() if certificate else None,
        "registration_exemption_reason": reason,
    }
    if valid:
        schema.model_validate(values)
    else:
        with pytest.raises(ValidationError):
            schema.model_validate(values)


@pytest.mark.parametrize(
    "website",
    [
        "javascript:alert(1)",
        "file:///private",
        "ftp://example.com",
        "https://user:secret@example.com",
        "https://example.com/path with space",
    ],
)
def test_website_rejects_unsafe_schemes_and_credentials(website):
    with pytest.raises(ValidationError):
        OrganizationUpdate(website_url=website)


@pytest.mark.parametrize("year", [True, "2000", 999, datetime.now(UTC).year + 1])
def test_establishment_year_is_an_integer_and_not_in_the_future(year):
    with pytest.raises(ValidationError):
        OrganizationUpdate(year_of_establishment=year)


def test_patch_cannot_remove_required_evidence_from_persisted_registered_record():
    row = SimpleNamespace(**{name: None for name in DETAIL_FIELDS})
    row.registration_status = "REGISTERED"
    row.registration_certificate_file_id = uuid.uuid4()
    validate_details(row)
    patch = OrganizationUpdate(registration_certificate_file_id=None)
    row.registration_certificate_file_id = patch.registration_certificate_file_id
    with pytest.raises(HTTPException, match="registration certificate"):
        validate_details(row)


def test_legacy_unknown_status_is_preserved_but_cannot_be_approved():
    row = SimpleNamespace(
        **{name: None for name in DETAIL_FIELDS},
    )
    validate_details(row)
    with pytest.raises(HTTPException, match="registration status"):
        validate_details(row, require_status=True)


@pytest.mark.asyncio
async def test_certificate_promotion_rejects_other_owners_or_wrong_purpose():
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset(), False)
    files = SimpleNamespace(
        promote_file=AsyncMock(side_effect=HTTPException(403, "Not owned"))
    )
    identifier = uuid.uuid4()
    with pytest.raises(HTTPException):
        await attach_certificate(files, actor, identifier)
    files.promote_file.assert_awaited_once_with(
        actor, identifier, allowed_purposes={"ORGANIZATION_REGISTRATION_CERTIFICATE"}
    )


@pytest.mark.asyncio
async def test_official_certificate_requires_staff_read_permission_before_lookup(
    monkeypatch,
):
    actor = WorkflowActor(uuid.uuid4(), frozenset({"profile.read"}), frozenset(), False)
    lookup = AsyncMock()
    monkeypatch.setattr(certificates.repo, "get", lookup)
    with pytest.raises(HTTPException) as error:
        await certificates.organization_certificate(
            uuid.uuid4(), actor, AsyncMock(), AsyncMock()
        )
    assert error.value.status_code == 403
    lookup.assert_not_awaited()


@pytest.mark.asyncio
async def test_other_applicants_cannot_download_request_certificate(monkeypatch):
    actor = WorkflowActor(uuid.uuid4(), frozenset({"profile.read"}), frozenset(), False)
    row = SimpleNamespace(id=uuid.uuid4(), applicant_user_id=uuid.uuid4())
    monkeypatch.setattr(certificates.repo, "get", AsyncMock(return_value=row))
    scope = AsyncMock(side_effect=HTTPException(403, "Outside scope"))
    monkeypatch.setattr(certificates, "review_scope", scope)
    download = AsyncMock()
    monkeypatch.setattr(certificates, "download", download)
    with pytest.raises(HTTPException):
        await certificates.request_certificate(
            row.id, actor, AsyncMock(), AsyncMock(), SimpleNamespace()
        )
    download.assert_not_awaited()


@pytest.mark.parametrize("schema", [OrganizationCreate, OrganizationRequestCreate])
@pytest.mark.parametrize(
    "status,field",
    [
        ("REGISTERED", "registration_certificate_file_id"),
        ("EXEMPT", "registration_exemption_reason"),
    ],
)
def test_registration_errors_identify_the_input_field(schema, status, field):
    values = {
        "name" if schema is OrganizationCreate else "organization_name": "Institution",
        "organization_type_id": uuid.uuid4(),
        "location_id": uuid.uuid4(),
        "registration_status": status,
    }
    with pytest.raises(ValidationError) as error:
        schema.model_validate(values)
    assert (field,) in [issue["loc"] for issue in error.value.errors()]


@pytest.mark.parametrize("schema", [OrganizationCreate, OrganizationUpdate])
def test_admin_contact_phone_is_validated_and_normalized(schema):
    values = (
        {
            "name": "Institution",
            "organization_type_id": uuid.uuid4(),
            "registration_status": "NOT_REGISTERED",
        }
        if schema is OrganizationCreate
        else {}
    )
    assert (
        schema.model_validate({**values, "phone": "17 123 456"}).phone == "+97517123456"
    )
    with pytest.raises(ValidationError) as error:
        schema.model_validate({**values, "phone": "123"})
    assert ("phone",) in [issue["loc"] for issue in error.value.errors()]


@pytest.mark.parametrize(
    "schema,field",
    [
        (OrganizationCreate, "name"),
        (OrganizationRequestCreate, "organization_name"),
    ],
)
def test_names_reject_null_characters(schema, field):
    values = (
        {"organization_type_id": uuid.uuid4(), "registration_status": "NOT_REGISTERED"}
        if schema is not OrganizationUpdate
        else {}
    )
    with pytest.raises(ValidationError) as error:
        schema.model_validate({**values, field: "Invalid\x00text"})
    assert (field,) in [issue["loc"] for issue in error.value.errors()]
