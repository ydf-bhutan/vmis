"""Typed events that must originate in the server, not model text."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class NameProposalEvent:
    proposal: dict[str, Any]
