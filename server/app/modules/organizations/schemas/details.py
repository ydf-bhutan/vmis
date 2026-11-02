"""Organization profile input and registration-evidence invariants."""

import uuid
from datetime import UTC, datetime
from typing import Literal, Self

from pydantic import (
    Field,
    HttpUrl,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_core import InitErrorDetails

from app.shared.workflow_schemas import Input

RegistrationStatus = Literal["REGISTERED", "NOT_REGISTERED", "EXEMPT"]
DETAIL_FIELDS = (
    "year_of_establishment",
    "acronym",
    "website_url",
    "vision",
    "mission",
    "registration_status",
    "registration_exemption_reason",
    "registration_certificate_file_id",
)


class OrganizationDetailsInput(Input):
    registration_number: str | None = Field(None, min_length=1, max_length=100)
    year_of_establishment: int | None = Field(None, ge=1000, le=9999, strict=True)
    acronym: str | None = Field(None, min_length=1, max_length=50)
    website_url: str | None = Field(None, min_length=1, max_length=2048)
    vision: str | None = Field(None, min_length=1, max_length=10000)
    mission: str | None = Field(None, min_length=1, max_length=10000)
    registration_status: RegistrationStatus | None = None
    registration_exemption_reason: str | None = Field(
        None, min_length=1, max_length=1000
    )
    registration_certificate_file_id: uuid.UUID | None = None

    @field_validator(
        "acronym",
        "vision",
        "mission",
        "registration_exemption_reason",
        "registration_number",
        "name",
        "organization_name",
        check_fields=False,
    )
    @classmethod
    def valid_text(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("Text must not contain null characters")
        if value is not None:
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                raise ValueError("Use valid Unicode text") from None
        return value

    @field_validator("year_of_establishment")
    @classmethod
    def past_or_present_year(cls, value: int | None) -> int | None:
        if value is not None and value > datetime.now(UTC).year:
            raise ValueError("Year of establishment cannot be in the future")
        return value

    @field_validator("website_url")
    @classmethod
    def safe_website(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(character.isspace() for character in value):
            raise ValueError("Website links must not contain whitespace")
        url = TypeAdapter(HttpUrl).validate_python(value)
        if url.username is not None or url.password is not None:
            raise ValueError("Website links must not contain credentials")
        result = str(url)
        if len(result) > 2048:
            raise ValueError("Website link is too long")
        return result

    @model_validator(mode="after")
    def registration_evidence(self) -> Self:
        status = self.registration_status
        certificate = self.registration_certificate_file_id
        reason = self.registration_exemption_reason
        number = self.registration_number
        errors: list[InitErrorDetails] = []

        def invalid(field: str, message: str) -> None:
            errors.append(
                {
                    "type": "value_error",
                    "loc": (field,),
                    "input": getattr(self, field),
                    "ctx": {"error": ValueError(message)},
                }
            )

        if status == "REGISTERED":
            if certificate is None:
                invalid(
                    "registration_certificate_file_id",
                    "Upload the registration certificate.",
                )
            if reason is not None:
                invalid(
                    "registration_exemption_reason",
                    "Registered records cannot include an exemption reason.",
                )
        elif status is not None:
            if certificate is not None:
                invalid(
                    "registration_certificate_file_id",
                    "A certificate is only accepted for registered records.",
                )
            if number is not None:
                invalid(
                    "registration_number",
                    "A registration number is only accepted for registered records.",
                )
            if status == "EXEMPT" and not reason:
                invalid(
                    "registration_exemption_reason",
                    "Explain why registration is not required.",
                )
            if status == "NOT_REGISTERED" and reason is not None:
                invalid(
                    "registration_exemption_reason",
                    "An exemption reason is only accepted when registration is not required.",
                )
        elif certificate is not None or reason is not None:
            invalid("registration_status", "Select a registration status.")
        if errors:
            raise ValidationError.from_exception_data(self.__class__.__name__, errors)
        return self


class OrganizationDirectoryDetailsRead(Input):
    year_of_establishment: int | None = None
    acronym: str | None = None
    website_url: str | None = None
    registration_status: RegistrationStatus | None = None


class OrganizationDetailsRead(OrganizationDirectoryDetailsRead):
    vision: str | None = None
    mission: str | None = None
