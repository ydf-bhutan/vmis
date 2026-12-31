import uuid
from datetime import datetime
from decimal import Decimal
from typing import ClassVar, Self

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.modules.locations.schemas.location import Latitude, Longitude
from app.modules.organizations.schemas.details import (
    DETAIL_FIELDS,
    OrganizationDetailsInput,
    OrganizationDirectoryDetailsRead,
    RegistrationStatus,
)
from app.shared.phone import RegistrationPhone
from app.shared.workflow_schemas import Name255, PatchInput, Read, RelatedRead


class OrganizationFields(OrganizationDetailsInput):
    registration_status: RegistrationStatus
    country_id: uuid.UUID | None = None
    organization_type_id: uuid.UUID
    email: EmailStr | None = Field(None, max_length=255)
    phone: RegistrationPhone | None = None
    location_id: uuid.UUID | None = None
    logo_file_id: uuid.UUID | None = None


class OrganizationCreate(OrganizationFields):
    name: Name255
    latitude: Latitude | None = None
    longitude: Longitude | None = None


class OrganizationDetailsPatch(OrganizationDetailsInput, PatchInput):
    @model_validator(mode="after")
    def registration_evidence(self) -> Self:
        # Cross-field validation uses the locked persisted record in the service.
        return self


class OrganizationUpdate(OrganizationDetailsPatch):
    nullable_fields: ClassVar[frozenset[str]] = frozenset(
        {
            *(set(DETAIL_FIELDS) - {"registration_status"}),
            "email",
            "phone",
            "location_id",
            "country_id",
            "logo_file_id",
            "latitude",
            "longitude",
        }
    )
    name: Name255 | None = None
    organization_type_id: uuid.UUID | None = None
    email: EmailStr | None = Field(None, max_length=255)
    phone: RegistrationPhone | None = None
    location_id: uuid.UUID | None = None
    country_id: uuid.UUID | None = None
    logo_file_id: uuid.UUID | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None


class OrganizationOption(BaseModel):
    id: uuid.UUID
    name: str
    logo_file_id: uuid.UUID | None


class OrganizationSummary(OrganizationDirectoryDetailsRead, Read):
    country_id: uuid.UUID | None
    organization_type_id: uuid.UUID
    name: str
    email: str | None
    phone: str | None
    location_id: uuid.UUID | None
    logo_file_id: uuid.UUID | None
    latitude: Decimal | None
    longitude: Decimal | None
    status: str


class OrganizationPublicDetails(OrganizationSummary):
    vision: str | None = None
    mission: str | None = None


class OrganizationResponse(RelatedRead, OrganizationPublicDetails):
    registration_exemption_reason: str | None = None
    registration_certificate_file_id: uuid.UUID | None = None
    created_by_user_id: uuid.UUID | None
    approved_by_user_id: uuid.UUID | None
    approved_at: datetime | None
    archived_at: datetime | None
