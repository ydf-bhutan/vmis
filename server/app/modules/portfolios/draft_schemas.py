import uuid
from typing import Literal, Self

import phonenumbers
from pydantic import AwareDatetime, ConfigDict, Field, field_validator, model_validator

from app.shared.review_text import optional_review_message
from app.shared.workflow_schemas import Input, Read

DraftStep = Literal["personal", "organization", "consent", "review"]


class PersonalDraftFields(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    firstName: str = Field("", max_length=100)
    middleName: str = Field("", max_length=100)
    lastName: str = Field("", max_length=100)
    cid: str = Field("", max_length=11)
    nationalityCountryId: str = Field("", max_length=36)
    cidStatus: Literal["", "HAS_CID", "NO_CID"] = ""
    dateOfBirth: str = Field("", max_length=10)
    gender: str = Field("", max_length=30)
    phone: str = Field("", max_length=30)
    phoneCountry: str = "BT"
    highestQualificationId: str = Field("", max_length=36)
    highestQualificationName: str = Field("", max_length=150)
    maritalStatus: str = Field("", max_length=30)
    country: str = Field("", max_length=36)
    locationId: str = Field("", max_length=36)
    address: str = Field("", max_length=2000)
    bio: str = Field("", max_length=2000)

    @field_validator("phoneCountry")
    @classmethod
    def supported_country(cls, value: str) -> str:
        if value not in phonenumbers.SUPPORTED_REGIONS:
            raise ValueError("Choose a supported calling-code country")
        return value


class OrganizationRequestLocation(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    country: str = Field("", max_length=36)
    countryCode: str = Field("", max_length=2)
    dzongkhag: str = Field("", max_length=36)
    gewog: str = Field("", max_length=36)
    chiwog: str = Field("", max_length=36)


class OrganizationDraftFields(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    mode: Literal["existing", "request", "pending", "independent"] = "existing"
    organizationId: str = Field("", max_length=36)
    organizationName: str = Field("", max_length=255)
    organizationType: str = Field("", max_length=36)
    organizationEmail: str = Field("", max_length=254)
    organizationPhone: str = Field("", max_length=30)
    organizationPhoneCountry: str = "BT"
    organizationLogoFileId: str = Field("", max_length=36)
    referenceNumber: str = Field("", max_length=100, exclude=True)
    applicationMessageHtml: str = Field("", max_length=12000)
    organizationYearOfEstablishment: str = Field("", max_length=4)
    organizationAcronym: str = Field("", max_length=50)
    organizationWebsite: str = Field("", max_length=2048)
    organizationVision: str = Field("", max_length=10000)
    organizationMission: str = Field("", max_length=10000)
    registrationStatus: Literal["", "REGISTERED", "NOT_REGISTERED", "EXEMPT"] = ""
    registrationExemptionReason: str = Field("", max_length=1000)
    requestLocation: OrganizationRequestLocation | None = None

    @field_validator("applicationMessageHtml")
    @classmethod
    def sanitize_application_message(cls, value: str) -> str:
        return optional_review_message(value) or ""

    @model_validator(mode="after")
    def location_is_for_requests_only(self) -> Self:
        if self.mode != "request" and self.organizationLogoFileId:
            raise ValueError(
                "Organization logos are only attached when requesting a new organization"
            )
        if self.mode != "request" and self.requestLocation is not None:
            raise ValueError(
                "Organization location is only used when requesting a new organization"
            )
        return self

    @field_validator("organizationPhoneCountry")
    @classmethod
    def supported_country(cls, value: str) -> str:
        return PersonalDraftFields.supported_country(value)


class ConsentDraftFields(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    guardianName: str = Field("", max_length=150)
    guardianRelationship: str = Field("", max_length=100)
    guardianPhone: str = Field("", max_length=30)
    guardianEmail: str = Field("", max_length=255)
    guardianPhoneCountry: str = "BT"
    currentConsentId: uuid.UUID | None = None
    currentConsentUpdatedAt: AwareDatetime | None = None

    @field_validator("guardianPhoneCountry")
    @classmethod
    def supported_country(cls, value: str) -> str:
        return PersonalDraftFields.supported_country(value)


class ProfileDraftData(Input):
    personal: PersonalDraftFields
    organization: OrganizationDraftFields
    consent: ConsentDraftFields | None = None


class ProfileDraftSave(Input):
    join_volunteer: bool = False
    version: int = Field(ge=0)
    step: DraftStep
    data: ProfileDraftData
    organization_logo_file_id: uuid.UUID | None = None
    organization_request_id: uuid.UUID | None = None
    supporting_file_id: uuid.UUID | None = None
    consent_file_id: uuid.UUID | None = None


class ProfileDraftRead(Read):
    version: int
    step: DraftStep
    data: ProfileDraftData
    organization_logo_file_id: uuid.UUID | None = None
    organization_request_id: uuid.UUID | None
    supporting_file_id: uuid.UUID | None
    supporting_file_name: str | None = None
    supporting_file_purpose: str | None = None
    organization_logo_file_name: str | None = None
    consent_file_id: uuid.UUID | None = None
    consent_file_name: str | None = None


class ProfileDraftVersion(Input):
    version: int = Field(ge=1)


class ProfileDraftFinish(ProfileDraftVersion):
    join_volunteer: bool = False
