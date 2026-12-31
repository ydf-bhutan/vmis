import uuid
from datetime import date, datetime
from typing import Annotated, ClassVar, Literal

from pydantic import AliasChoices, ConfigDict, Field, StringConstraints, field_validator

from app.modules.users.models import GenderCode
from app.modules.users.schemas import VolunteerRegister
from app.shared.dates import business_today
from app.shared.phone import RegistrationPhone
from app.shared.workflow_schemas import Input, PatchInput, Read


class BasicAccountRegister(VolunteerRegister):
    model_config = ConfigDict(extra="forbid")


class PersonalProfileUpdate(PatchInput):
    username: (
        Annotated[
            str,
            StringConstraints(
                min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$"
            ),
        ]
        | None
    ) = None

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str | None) -> str | None:
        return value.strip().lower() if value else value

    nullable_fields: ClassVar[frozenset[str]] = frozenset(
        {
            "last_name",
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
    first_name: (
        Annotated[str, StringConstraints(min_length=1, max_length=100)] | None
    ) = None
    last_name: str | None = Field(None, max_length=100)
    date_of_birth: date | None = None
    cid: str | None = Field(None, pattern=r"^[0-9]{11}$")
    nationality_country_id: uuid.UUID | None = None
    cid_status: Literal["HAS_CID", "NO_CID"] | None = None
    gender: GenderCode | None = None
    phone: RegistrationPhone | None = None
    location_id: uuid.UUID | None = Field(
        None, description="Deepest selected current-address location"
    )
    country_id: uuid.UUID | None = Field(None, description="Current-address country")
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

    @field_validator("last_name", mode="before")
    @classmethod
    def normalize_optional_name(cls, value: object) -> object:
        return (value.strip() or None) if isinstance(value, str) else value

    @field_validator("bio", mode="before")
    @classmethod
    def normalize_bio(cls, value: object) -> object:
        return (value.strip() or None) if isinstance(value, str) else value

    @field_validator("date_of_birth")
    @classmethod
    def past_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value >= business_today():
            raise ValueError("Date of birth must be in the past")
        return value


class PersonalProfileResponse(Input):
    model_config = ConfigDict(from_attributes=True)
    user_id: uuid.UUID
    first_name: str | None
    last_name: str | None
    date_of_birth: date | None
    gender: GenderCode | None
    phone: str | None
    location_id: uuid.UUID | None
    country_id: uuid.UUID | None
    marital_status: str | None
    address_text: str | None
    bio: str | None


class OwnPersonalProfileResponse(PersonalProfileResponse):
    cid: str | None = None
    nationality_country_id: uuid.UUID | None = None
    cid_status: str | None = None


class VolunteerProfileUpdate(PatchInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset(
        {
            "education_details",
            "motivation",
            "qualification_id",
        }
    )
    qualification_id: uuid.UUID | None = None
    education_details: str | None = Field(None, max_length=2000)
    motivation: str | None = Field(None, max_length=2000)


class VolunteerProfileResponse(Read):
    id: uuid.UUID = Field(validation_alias=AliasChoices("programme_id", "id"))
    created_at: datetime = Field(
        validation_alias=AliasChoices("programme_created_at", "created_at")
    )
    updated_at: datetime = Field(
        validation_alias=AliasChoices("programme_updated_at", "updated_at")
    )
    qualification_id: uuid.UUID | None
    qualification: str | None
    user_id: uuid.UUID
    skills: list[str]
    education_details: str | None
    motivation: str | None
