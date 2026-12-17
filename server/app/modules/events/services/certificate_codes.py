"""Short, readable certificate codes such as YVIA-2026-K7Q4-M9XD."""

import re
import secrets

PREFIX = "YVIA"
# Crockford base32: no I, L, O or U, so codes read back unambiguously.
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_RANDOM_LENGTH = 8
_TYPO = str.maketrans({"O": "0", "I": "1", "L": "1"})
_NORMALIZED = re.compile(rf"^{PREFIX}(\d{{4}})([{ALPHABET}]{{{_RANDOM_LENGTH}}})$")


def new_certificate_code(year: int) -> str:
    """Return a new code with about 40 random bits for the given issue year."""
    random = "".join(secrets.choice(ALPHABET) for _ in range(_RANDOM_LENGTH))
    return f"{PREFIX}-{year:04d}-{random[:4]}-{random[4:]}"


def normalize_certificate_code(value: str) -> str | None:
    """Return the canonical code for user input, ignoring case, spaces and dashes."""
    compact = re.sub(r"[^0-9A-Za-z]", "", value).upper()
    if not compact.startswith(PREFIX) or len(compact) > 32:
        return None
    rest = compact[len(PREFIX) :]
    candidate = PREFIX + rest[:4] + rest[4:].translate(_TYPO)
    match = _NORMALIZED.fullmatch(candidate)
    if match is None:
        return None
    year, random = match.groups()
    return f"{PREFIX}-{year}-{random[:4]}-{random[4:]}"
