"""Dates and the shared shape of an email."""

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


PREFERENCES_NOTE = (
    "You can choose which emails you receive on the Notifications page in VMIS."
)


@dataclass(frozen=True)
class EmailTemplate:
    subject: str
    title: str
    paragraphs: tuple[str, ...]
    preheader: str = "An update from VMIS, Bhutan Youth Development Fund."
    action_url: str | None = None
    action_label: str = "View in VMIS"
    note: str = (
        "For your privacy, full details are shown only after you log in to VMIS."
    )
    code: str | None = None
    code_hint: str | None = None
    link_fallback: bool = False
    first_name: str | None = None
    facts: tuple[tuple[str, str], ...] = ()
    items: tuple[tuple[str, str], ...] = ()
    steps_title: str = "What to do next"
    steps: tuple[str, ...] = ()

    @property
    def greeting(self) -> str:
        return f"Hello {self.first_name}," if self.first_name else "Hello,"


def time(value: datetime) -> str:
    return f"{value.hour % 12 or 12}:{value.minute:02d} {'AM' if value.hour < 12 else 'PM'}"


def _date(value: datetime) -> str:
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def long_date(value: datetime) -> str:
    return f"{WEEKDAYS[value.weekday()]}, {_date(value)}"


def event_start(value: datetime, timezone_name: str) -> str:
    local = value.astimezone(ZoneInfo(timezone_name))
    zone = "Bhutan time" if timezone_name == "Asia/Thimphu" else timezone_name
    return f"{long_date(local)} at {time(local)} ({zone})"


def readable_expiry(value: datetime) -> str:
    """Explicit business timezone, no seconds/microseconds or locale-dependent date."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Email expiry must include a timezone")
    local = value.astimezone(ZoneInfo("Asia/Thimphu"))
    return f"{time(local)} on {_date(local)} (Bhutan time)"


def sentence_case(value: str) -> str:
    return value[:1].upper() + value[1:]
