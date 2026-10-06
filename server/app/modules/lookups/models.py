"""Compatibility imports; locations and organizations own these tables."""

from app.modules.locations.models import Country, Location, LocationType
from app.modules.organizations.models import Organization

__all__ = ["Country", "Location", "LocationType", "Organization"]
