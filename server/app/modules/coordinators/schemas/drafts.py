import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.workflow_schemas import Input, Read

CoordinatorKind = Literal["cluster", "dzongkhag"]
DraftStep = Literal["details", "scope", "application", "review"]


class CoordinatorDraftFields(BaseModel):
    """Bounded incomplete form values. Credentials and workflow fields are forbidden."""

    model_config = ConfigDict(extra="forbid", str_max_length=4000)
    legacyOrganizationAddress: str | None = Field(None, max_length=2000, exclude=True)
    firstName: str = Field("", max_length=100)
    middleName: str = Field("", max_length=100)
    lastName: str = Field("", max_length=100)
    gender: str = Field("", max_length=20)
    dateOfBirth: str = Field("", max_length=10)
    phone: str = Field("", max_length=30)
    phoneCountry: str = Field("BT", pattern="^[A-Z]{2}$")
    maritalStatus: str = Field("", max_length=30)
    qualification: str = Field("", max_length=36)
    designation: str = Field("", max_length=255)
    organizationAffiliationConfirmed: bool = False
    country: str = Field("", max_length=36)
    countryCode: str = Field("", max_length=2)
    dzongkhag: str = Field("", max_length=36)
    gewog: str = Field("", max_length=36)
    chiwog: str = Field("", max_length=36)
    organizationId: str = Field("", max_length=36)
    organizationName: str = Field("", max_length=255)
    organizationType: str = Field("", max_length=36)
    organizationEmail: str = Field("", max_length=254)
    organizationPhone: str = Field("", max_length=30)
    organizationPhoneCountry: str = Field("BT", pattern="^[A-Z]{2}$")
    organizationLogoFileId: str = Field("", max_length=36)
    referenceNumber: str = Field("", max_length=100, exclude=True)
    organizationYearOfEstablishment: str = Field("", max_length=4)
    organizationAcronym: str = Field("", max_length=50)
    organizationWebsite: str = Field("", max_length=2048)
    organizationVision: str = Field("", max_length=10000)
    organizationMission: str = Field("", max_length=10000)
    registrationStatus: Literal["", "REGISTERED", "NOT_REGISTERED", "EXEMPT"] = ""
    registrationExemptionReason: str = Field("", max_length=1000)
    reason: str = ""
    experience: str = Field("", exclude=True)  # Accept and discard older drafts.


class CoordinatorDraftSave(Input):
    version: int = Field(ge=1)
    step: DraftStep
    data: CoordinatorDraftFields
    request_organization: bool = False
    organization_logo_file_id: uuid.UUID | None = None
    organization_request_id: uuid.UUID | None = None
    organization_supporting_file_id: uuid.UUID | None = None
    supporting_file_id: uuid.UUID | None = None
    psea_certificate_file_id: uuid.UUID | None = None


class CoordinatorDraftRead(Read):
    kind: CoordinatorKind
    version: int
    step: DraftStep
    data: CoordinatorDraftFields
    request_organization: bool
    organization_logo_file_id: uuid.UUID | None = None
    organization_request_id: uuid.UUID | None
    organization_supporting_file_id: uuid.UUID | None
    supporting_file_id: uuid.UUID | None
    psea_certificate_file_id: uuid.UUID | None
    file_names: dict[str, str] = Field(default_factory=dict)
    file_purposes: dict[str, str] = Field(default_factory=dict)
