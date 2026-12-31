import uuid
from datetime import datetime
from typing import ClassVar

from pydantic import EmailStr, Field

from app.modules.organizations.schemas.details import (
    DETAIL_FIELDS,
    OrganizationDetailsRead,
)
from app.modules.organizations.schemas.organization import (
    OrganizationDetailsPatch,
    OrganizationFields,
)
from app.shared.phone import RegistrationPhone
from app.shared.workflow_schemas import ActionRead, Input, Name255, Read, RelatedRead


class OrganizationRequestCreate(OrganizationFields):
    organization_name: Name255
    phone: RegistrationPhone | None = None


class OrganizationRequestUpdate(OrganizationDetailsPatch):
    nullable_fields: ClassVar[frozenset[str]] = frozenset(
        {
            *(set(DETAIL_FIELDS) - {"registration_status"}),
            "email",
            "phone",
            "location_id",
            "country_id",
            "logo_file_id",
        }
    )
    organization_name: Name255 | None = None
    organization_type_id: uuid.UUID | None = None
    email: EmailStr | None = Field(None, max_length=255)
    phone: RegistrationPhone | None = None
    location_id: uuid.UUID | None = None
    country_id: uuid.UUID | None = None
    logo_file_id: uuid.UUID | None = None


class OrganizationRequestResponse(RelatedRead, OrganizationDetailsRead, Read):
    registration_exemption_reason: str | None = None
    registration_certificate_file_id: uuid.UUID | None = None
    country_id: uuid.UUID | None
    applicant_user_id: uuid.UUID | None
    organization_name: str
    organization_type_id: uuid.UUID
    email: str | None
    phone: str | None
    location_id: uuid.UUID | None
    logo_file_id: uuid.UUID | None
    supporting_file_id: uuid.UUID | None = Field(
        None,
        deprecated=True,
        description="Historical supporting document. New writes use registration_certificate_file_id.",
    )
    status: str
    submitted_at: datetime
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    review_comment: str | None
    approved_organization_id: uuid.UUID | None
    actions: list[ActionRead] = Field(default_factory=list)


class OrganizationRequestApprove(Input):
    existing_organization_id: uuid.UUID | None = None
    comment: str | None = Field(None, max_length=2000)
