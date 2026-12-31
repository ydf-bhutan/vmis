"""What a certificate says."""

import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.modules.events.schemas.certificate_facts import CertificateFacts

_PLACEHOLDER = re.compile(
    r"(?:\b(?:bearing|holding|with)\s+)?(?:\bCID\b\s*(?:No\.?|number)?\s*)?\{\{[^{}]*\}\}",
    re.IGNORECASE,
)


def strip_placeholders(text: str) -> str:
    """Remove old-editor merge fields such as ``bearing CID No. {{volunteer_cid}}``.

    The new designs add the volunteer's name, the event and the details
    themselves and never print a CID, so these fields would print literally.
    """
    # A comma right after a removed field would be left dangling.
    cleaned = re.sub(r"\x00\s*[,;]?", " ", _PLACEHOLDER.sub("\x00", text))
    cleaned = cleaned.replace("{{", "").replace("}}", "")
    return " ".join(cleaned.split()).strip(" ,;")


def local(value: datetime, timezone_name: str) -> date:
    try:
        return value.astimezone(ZoneInfo(timezone_name)).date()
    except (KeyError, ValueError):
        return value.date()


def long_date(value: date) -> str:
    return f"{value.day} {value:%B} {value.year}"


def date_range(start: datetime | None, end: datetime | None, timezone_name: str) -> str:
    if start is None:
        return ""
    first = local(start, timezone_name)
    last = local(end, timezone_name) if end else first
    if last <= first:
        return long_date(first)
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day}–{last.day} {first:%B} {first.year}"
    if first.year == last.year:
        return f"{first.day} {first:%B} – {last.day} {last:%B} {first.year}"
    return f"{long_date(first)} – {long_date(last)}"


def hours_text(value: Decimal) -> str:
    amount = Decimal(value).quantize(Decimal("0.01")).normalize()
    text = f"{amount:f}"
    return f"{text} verified hour{'' if amount == 1 else 's'}"


def detail_parts(facts: CertificateFacts) -> list[str]:
    parts = []
    if facts.kind == "EVENT":
        if facts.details.event_date:
            parts.append(
                date_range(facts.event_start, facts.event_end, facts.timezone_name)
            )
        if facts.details.event_type and facts.event_type_name:
            parts.append(facts.event_type_name)
    if facts.details.hours and Decimal(facts.verified_hours) > 0:
        parts.append(hours_text(facts.verified_hours))
    return [part for part in parts if part]


def detail_line(facts: CertificateFacts) -> str:
    return " · ".join(detail_parts(facts))
