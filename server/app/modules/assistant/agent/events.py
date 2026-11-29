"""Typed events that must originate in the server, not model text."""

from dataclasses import dataclass


@dataclass(frozen=True)
class VolunteerShortlistingEvent:
    """Offer the authorized shortlist workflow."""
