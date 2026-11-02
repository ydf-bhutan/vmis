import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, ClassVar, Self

from pydantic import (
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.locations.schemas.location import Latitude, Longitude
from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)
from app.shared.phone import RegistrationPhone
from app.shared.review_text import optional_review_message
from app.shared.workflow_schemas import ActionRead, Input, Name255, PatchInput, Read

from .details import (
    DETAIL_FIELDS,
    OrganizationDetailsInput,
    OrganizationDetailsRead,
    OrganizationDirectoryDetailsRead,
    RegistrationStatus,
)


class OrganizationTypeCreate(Input):
    code: Annotated[
        str,
        StringConstraints(
            to_upper=True,
            pattern=r"^[A-Za-z][A-Za-z0-9_]*$",
            min_length=1,
            max_length=50,
        ),
    ]
    name: Annotated[
        str, StringConstraints(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
    ]
    description: str | None = Field(None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH)


class OrganizationTypeUpdate(PatchInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({"description"})
    name: (
        Annotated[
            str, StringConstraints(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
        ]
        | None
    ) = None
    description: str | None = Field(None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH)


class OrganizationTypeResponse(Read):
    code: str
    name: str
    description: str | None
    is_active: bool


class OrganizationFields(OrganizationDetailsInput):
    registration_status: RegistrationStatus
    country_id: uuid.UUID | None = None
    organization_type_id: uuid.UUID
    registration_number: (
        Annotated[str, StringConstraints(min_length=1, max_length=100)] | None
    ) = None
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
            "registration_number",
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
    registration_number: str | None = Field(None, min_length=1, max_length=100)
    email: EmailStr | None = Field(None, max_length=255)
    phone: RegistrationPhone | None = None
    location_id: uuid.UUID | None = None
    country_id: uuid.UUID | None = None
    logo_file_id: uuid.UUID | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None


class OrganizationSummary(OrganizationDirectoryDetailsRead, Read):
    country_id: uuid.UUID | None
    organization_type_id: uuid.UUID
    name: str
    registration_number: str | None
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


class OrganizationResponse(OrganizationPublicDetails):
    registration_exemption_reason: str | None = None
    registration_certificate_file_id: uuid.UUID | None = None
    created_by_user_id: uuid.UUID | None
    approved_by_user_id: uuid.UUID | None
    approved_at: datetime | None
    archived_at: datetime | None


class OrganizationRequestCreate(OrganizationFields):
    organization_name: Name255
    phone: RegistrationPhone | None = None


class OrganizationRequestUpdate(OrganizationDetailsPatch):
    nullable_fields: ClassVar[frozenset[str]] = frozenset(
        {
            *(set(DETAIL_FIELDS) - {"registration_status"}),
            "registration_number",
            "email",
            "phone",
            "location_id",
            "country_id",
            "logo_file_id",
        }
    )
    organization_name: Name255 | None = None
    organization_type_id: uuid.UUID | None = None
    registration_number: str | None = Field(None, min_length=1, max_length=100)
    email: EmailStr | None = Field(None, max_length=255)
    phone: RegistrationPhone | None = None
    location_id: uuid.UUID | None = None
    country_id: uuid.UUID | None = None
    logo_file_id: uuid.UUID | None = None


class OrganizationRequestResponse(OrganizationDetailsRead, Read):
    registration_exemption_reason: str | None = None
    registration_certificate_file_id: uuid.UUID | None = None
    country_id: uuid.UUID | None
    applicant_user_id: uuid.UUID | None
    organization_name: str
    organization_type_id: uuid.UUID
    registration_number: str | None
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


class MembershipCreate(Input):
    organization_id: uuid.UUID
    is_primary: bool = True
    application_message_html: str | None = Field(None, max_length=12000)

    @field_validator("application_message_html")
    @classmethod
    def sanitize_application_message(cls, value: str | None) -> str | None:
        return optional_review_message(value)


class MembershipResponse(Read):
    version: int = 1
    review_comment_html: str | None = None
    user_id: uuid.UUID | None
    organization_id: uuid.UUID
    membership_type: str
    status: str
    is_primary: bool
    joined_at: datetime | None
    left_at: datetime | None
    approved_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None = None
    review_comment: str | None = None


class OwnMembershipResponse(MembershipResponse):
    organization_name: str
