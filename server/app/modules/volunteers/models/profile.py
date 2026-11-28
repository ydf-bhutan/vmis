"""Compatibility import: programme details have one shared portfolio model."""
from app.modules.portfolios.models import UserPortfolio as VolunteerProfile

__all__ = ["VolunteerProfile"]
