"""What a live update tells the browser: never content, only what to refresh."""

import json
from typing import NamedTuple

SPREAD_PER_CLIENT_MS = 20
MAX_SPREAD_MS = 20_000


class Hint(NamedTuple):
    # The recipient's own applications, roles or permissions may have changed.
    account: bool = False
    # Browsers wait a random part of this, so a large audience does not refresh at once.
    spread: int = 0

    def merge(self, other: "Hint") -> "Hint":
        return Hint(self.account or other.account, max(self.spread, other.spread))

    def encode(self) -> str:
        return json.dumps(self._asdict(), separators=(",", ":"))


def decode(value: bytes) -> Hint:
    try:
        data = json.loads(value)
        return Hint(bool(data["account"]), int(data["spread"]))
    except (ValueError, KeyError, TypeError):
        return Hint(account=True)  # A worker from the previous release.


def spread_for(clients: int) -> int:
    """Nothing noticeable for one person; two seconds for a hundred."""
    return min(MAX_SPREAD_MS, clients * SPREAD_PER_CLIENT_MS)


def affects_account(category: str, notification_type: str) -> bool:
    """Reviewers' requests and operational alerts do not change the reader's own access."""
    return category in {"SYSTEM", "WORKFLOW"} and not (
        notification_type.endswith(".REVIEW_REQUIRED")
        or notification_type in {"REVIEW_REMINDER", "EMAIL_DELIVERY_PROBLEM"}
    )
