"""Register all model tables for API and standalone management-command sessions."""

from functools import lru_cache
from importlib import import_module


@lru_cache
def register_models() -> None:
    import_module("app.db.read_cache")
    for domain in (
        "assistant",
        "audit",
        "knowledge",
        "announcements",
        "users",
        "roles",
        "permissions",
        "auth",
        "locations",
        "files",
        "organizations",
        "volunteers",
        "volunteer_shortlists",
        "portfolios",
        "portfolio_records",
        "coordinators",
        "public_coordinators",
        "onboarding",
        "emails",
        "notifications",
        "event_types",
        "occupations",
        "qualifications",
        "resource_categories",
        "resources",
        "skills",
        "badge_rules",
        "focus_areas",
        "gnh_pillars",
        "sdgs",
        "testimonials",
        "events",
        "reports",
        "service_hours",
        "feedback",
    ):
        import_module(f"app.modules.{domain}.models")
