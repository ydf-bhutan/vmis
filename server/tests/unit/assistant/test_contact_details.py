"""Contact details are recognised, and dates, amounts and codes are not."""

import pytest

from app.modules.assistant.services.contact_details import (
    NO_EMAIL,
    NO_PHONE,
    asks_for_contact,
    without_contacts,
)


@pytest.mark.parametrize(
    "text",
    [
        "+975 - 17 000 101",
        "+975 17000101",
        "17000101",
        "77 00 01 01",
        "Tel: 02-000111",
        "Phone 02 000 111",
        "call (02) 000111",
        "+1 (555) 010-0100",
    ],
)
def test_phone_numbers_are_left_out(text):
    hidden = without_contacts(f"Dawa, {text}, director")
    assert NO_PHONE in hidden
    assert "000" not in hidden and "0100" not in hidden
    assert hidden.startswith("Dawa") and hidden.endswith(", director")


def test_email_addresses_are_left_out():
    text = "dawa.example@office.example | director"
    assert without_contacts(text) == f"{NO_EMAIL} | director"


@pytest.mark.parametrize(
    "text",
    [
        "From 2025-2026, on 17 May 2026 and 09-11-2024",
        "Nu. 1,650,000 or 17,000,000 in total",
        "Act No. 2011/45, form VMIS-0042-17",
        "ISO/IEC 27001:2022, 17.5 km, 16:30 to 17:00",
        "The call for papers closes on 12 May",
        "| 2024 | 1,200 | 35 |",
    ],
)
def test_other_numbers_stay(text):
    assert without_contacts(text) == text


@pytest.mark.parametrize(
    ("question", "asked"),
    [
        ("How can I contact the office?", True),
        ("What is Dawa's phone number?", True),
        ("Who do I report an accident to?", True),
        ("Is there an emergency line?", True),
        ("Which certificates did Dawa get?", False),
        ("What is the number of seats?", False),
        ("What is the course called?", False),
    ],
)
def test_contact_details_are_given_when_asked_for(question, asked):
    assert asks_for_contact(question) is asked
