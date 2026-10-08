"""Register all model tables for API and standalone management-command sessions."""

from functools import lru_cache
from importlib import import_module


@lru_cache
def register_models() -> None:
    for domain in (
        "users",
        "roles",
        "permissions",
        "auth",
        "locations",
        "files",
        "organizations",
        "volunteers",
        "coordinators",
        "onboarding",
        "emails",
        "notifications",
        "resources",
    ):
        import_module(f"app.modules.{domain}.models")
