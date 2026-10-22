"""Country-aware registration phone validation and E.164 storage normalization."""

import re
from typing import Annotated

import phonenumbers
from pydantic import AfterValidator, StringConstraints


def normalize_phone(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"\+?[0-9][0-9\s().-]*", value):
        raise ValueError("Enter a valid phone number with its country calling code")
    try:
        # Preserve support for existing Bhutan national-number API consumers.
        number = phonenumbers.parse(value, None if value.startswith("+") else "BT")
    except phonenumbers.NumberParseException:
        raise ValueError(
            "Enter a valid phone number with its country calling code"
        ) from None
    if number.extension or not phonenumbers.is_valid_number(number):
        raise ValueError("Enter a valid phone number for its country calling code")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


RegistrationPhone = Annotated[
    str,
    StringConstraints(min_length=1, max_length=30),
    AfterValidator(normalize_phone),
]
