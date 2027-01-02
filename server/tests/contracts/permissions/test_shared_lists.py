"""Pages share one API for each kind of list.

A new list of people or choices fails here until it reuses a shared API, or its
reason is written down. See "Filters, dropdowns and names" in
docs/PERMISSIONS_REVIEW_PLAN.md.
"""

import re
from typing import get_args

from fastapi.routing import APIRoute, iter_route_contexts
from pydantic import BaseModel

from app.main import app

SHARED = {
    "/api/v1/lookups/users",
    "/api/v1/lookups/roles",
    "/api/v1/lookups/skills",
    "/api/v1/admin/organizations/options",
    "/api/v1/organizations/options",
    "/api/v1/locations/search",
}
# Choices for one form, loaded with that form's own permission.
FORM_OPTIONS = {
    "/api/v1/announcements/options",
    "/api/v1/badge-rules/options",
    "/api/v1/events/options",
    "/api/v1/knowledge/documents/options",
    "/api/v1/me/portfolio-records/options/categories",
    "/api/v1/onboarding/options",
    "/api/v1/programme-reports/options",
    "/api/v1/public/coordinators/options",
    "/api/v1/resources/options",
}
CHOICES = re.compile(r"options|lookups|choices|candidates|recipients|/search$")
PERSON = {"id", "user_id", "name", "full_name", "username", "email", "avatar_file_id"}


def _lists_only_people(model) -> bool:
    """A bare picker row: an identity and nothing about the page's own records."""
    field = getattr(model, "model_fields", {}).get("data")
    if field is None:
        return False
    for item in get_args(field.annotation):
        # A list may itself sit inside the generic response.
        item = next(iter(get_args(item)), item)
        if isinstance(item, type) and issubclass(item, BaseModel):
            names = set(item.model_fields)
            if names <= PERSON and names & {"username", "email", "avatar_file_id"}:
                return True
    return False


def test_every_choice_list_is_shared_or_has_a_reason():
    routes = [
        route
        for route in iter_route_contexts(app.routes)
        if isinstance(route.original_route, APIRoute) and "GET" in route.methods
    ]
    choices = {route.path for route in routes if CHOICES.search(route.path)}
    people = {
        route.path
        for route in routes
        if _lists_only_people(route.original_route.response_model)
    }
    assert people == {"/api/v1/lookups/users"}
    assert choices == SHARED | FORM_OPTIONS
