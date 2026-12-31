import uuid
from datetime import date
from decimal import Decimal
from typing import ClassVar, Literal

from pydantic import Field, field_validator

from app.modules.auth.schemas.current_user import CurrentUserRead
from app.modules.coordinators.schemas.assignment import AssignmentRecord
from app.modules.portfolio_records.schemas.portfolio_record import ApprovedRecord
from app.modules.users.models import GenderCode
from app.modules.users.schemas.account import (
    AccountCountry,
    AccountLocation,
    AccountMembership,
)
from app.modules.users.schemas.management import UserRoleRead
from app.modules.volunteers.schemas.directory import VolunteerEligibility
from app.modules.volunteers.schemas.profile import (
    OwnPersonalProfileResponse,
    VolunteerProfileResponse,
    VolunteerProfileUpdate,
)
from app.shared.dates import business_today
from app.shared.phone import RegistrationPhone
from app.shared.review_text import optional_review_message
from app.shared.workflow_schemas import Input, PatchInput


class PortfolioAssignmentRead(AssignmentRecord):
    scope_name: str
    is_current: bool


class ProfileOrganizationSetup(Input):
    complete: bool
    required: bool
    pending_request_id: uuid.UUID | None = None
    pending_request_name: str | None = None


class PortfolioVolunteerHours(Input):
    verified: Decimal
    pending: Decimal
    coordinator: Decimal
    combined: Decimal


class PortfolioRead(Input):
    volunteer_hours: PortfolioVolunteerHours | None = None
    has_coordinator_contributions: bool = False
    can_view_account: bool = False
    approved_records: list[ApprovedRecord] = Field(default_factory=list)
    profile_records: list[ApprovedRecord] = Field(default_factory=list)
    account: CurrentUserRead
    roles: list[UserRoleRead]
    profile: OwnPersonalProfileResponse | None
    participation: VolunteerProfileResponse | None
    country: AccountCountry | None
    location_path: list[AccountLocation]
    membership: AccountMembership | None
    organization_setup: ProfileOrganizationSetup
    eligibility: VolunteerEligibility
    organization_assignments: list[PortfolioAssignmentRead] = Field(
        default_factory=list
    )
    administrative_area_assignments: list[PortfolioAssignmentRead] = Field(
        default_factory=list
    )


class PortfolioPersonalUpdate(PatchInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset(
        {
            "gender",
            "phone",
            "location_id",
            "country_id",
            "marital_status",
            "address_text",
            "bio",
            "cid",
            "nationality_country_id",
            "cid_status",
        }
    )
    date_of_birth: date | None = None
    cid: str | None = Field(None, pattern=r"^[0-9]{11}$")
    nationality_country_id: uuid.UUID | None = None
    cid_status: Literal["HAS_CID", "NO_CID"] | None = None
    gender: GenderCode | None = None
    phone: RegistrationPhone | None = None
    country_id: uuid.UUID | None = Field(None, description="Current-address country")
    location_id: uuid.UUID | None = Field(
        None, description="Deepest selected current-address location"
    )
    marital_status: (
        Literal[
            "Single",
            "Married",
            "Divorced",
            "Widowed",
            "Separated",
            "Other",
            "Prefer not to say",
        ]
        | None
    ) = None
    address_text: str | None = Field(
        None, max_length=2000, description="Supplementary current-address details"
    )
    bio: str | None = Field(None, max_length=2000)

    @field_validator("date_of_birth")
    @classmethod
    def past_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value >= business_today():
            raise ValueError("Date of birth must be in the past")
        return value

    @field_validator("bio", mode="before")
    @classmethod
    def normalize_bio(cls, value: object) -> object:
        return (value.strip() or None) if isinstance(value, str) else value


class PortfolioSetupPersonal(PortfolioPersonalUpdate):
    nationality_country_id: uuid.UUID
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str | None = Field(None, max_length=100)
    date_of_birth: date
    gender: GenderCode
    phone: RegistrationPhone
    nullable_fields: ClassVar[frozenset[str]] = (
        PortfolioPersonalUpdate.nullable_fields | {"last_name"}
    )

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def trim_names(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class PortfolioCompleteInput(Input):
    personal: PortfolioSetupPersonal
    participation: VolunteerProfileUpdate | None = None


class ManagedPortfolioUpdate(Input):
    """Administrator edits to another person's profile; names stay with the account."""

    personal: PortfolioPersonalUpdate | None = None
    participation: VolunteerProfileUpdate | None = None


class ProfileOrganizationInput(Input):
    organization_id: uuid.UUID
    application_message_html: str | None = Field(None, max_length=12000)

    @field_validator("application_message_html")
    @classmethod
    def sanitize_application_message(cls, value: str | None) -> str | None:
        return optional_review_message(value)
