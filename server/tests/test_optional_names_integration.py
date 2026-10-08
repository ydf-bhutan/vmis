"""Single-name registrations and optional split-name profile workflows."""

import uuid

import pytest
import test_onboarding_integration as flows
from pydantic import ValidationError

from app.modules.auth.services.security import create_access_token
from app.modules.users.models import UserProfile
from app.modules.users.schemas.volunteer import VolunteerRegister
from app.modules.volunteers.schemas import BasicAccountRegister, PersonalProfileUpdate
from app.modules.volunteers.services.eligibility import calculate

api = flows.api
files_api = flows.files_api
workflow = flows.workflow
pytestmark = flows.pytestmark


@pytest.mark.parametrize("path", ["/volunteers/register", "/auth/register"])
@pytest.mark.parametrize(
    "optional",
    [
        {},
        {"last_name": None, "middle_name": "  Dorji  "},
        {"last_name": "  ", "middle_name": "  "},
    ],
)
async def test_registration_accepts_omitted_null_and_blank_optional_names(
    workflow, path, optional
):
    w = workflow
    row = await flows.call(
        w,
        "POST",
        path,
        {
            "email": "single-name@names.example.com",
            "username": "single-name",
            "password": "single-name-test-password",
            "first_name": "  Pema  ",
            **optional,
        },
        as_user="anonymous",
        expected=201,
    )
    assert row["first_name"] == "Pema" and row["last_name"] is None
    expected_middle = "Dorji" if optional.get("middle_name", "").strip() else None
    assert row["middle_name"] == expected_middle
    identifier = uuid.UUID(row["id"])
    profile = await w["db"].get(UserProfile, identifier)
    assert profile.last_name is None and profile.middle_name == expected_middle
    w["headers"]["single"] = {
        "Authorization": "Bearer " + create_access_token(identifier, w["settings"])
    }
    identity = await flows.call(w, "GET", "/auth/me", as_user="single")
    assert identity["full_name"] == ("Pema Dorji" if expected_middle else "Pema")
    detail = await flows.call(w, "GET", "/me/profile", as_user="single")
    assert detail["last_name"] is None


async def test_profile_clear_preserve_creation_and_first_name_requirement(workflow):
    w = workflow
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"first_name": "Pema", "middle_name": "  Dorji  ", "last_name": "  "},
        as_user="volunteer",
    )
    identity = await flows.call(w, "GET", "/auth/me", as_user="volunteer")
    assert identity["full_name"] == "Pema Dorji" and identity["last_name"] is None
    result = await flows.call(
        w, "PATCH", "/me/profile", {"phone": "+97517234567"}, as_user="volunteer"
    )
    assert result["middle_name"] == "Dorji" and result["last_name"] is None
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"middle_name": None, "last_name": None},
        as_user="volunteer",
    )
    assert (await flows.call(w, "GET", "/auth/me", as_user="volunteer"))[
        "full_name"
    ] == "Pema"
    for first in [None, "", " "]:
        await flows.call(
            w,
            "PATCH",
            "/me/profile",
            {"first_name": first},
            as_user="volunteer",
            expected=422,
        )
    profile = await w["db"].get(UserProfile, w["users"]["applicant"])
    await w["db"].delete(profile)
    await w["db"].commit()
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"middle_name": "Dorji"},
        as_user="applicant",
        expected=422,
    )
    result = await flows.call(
        w, "PATCH", "/me/profile", {"first_name": "Pema"}, as_user="applicant"
    )
    assert result["first_name"] == "Pema" and result["last_name"] is None


async def test_single_name_eligibility_and_middle_name_directory_search(workflow):
    w = workflow
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"first_name": "Pema", "middle_name": "Dorji", "last_name": None},
        as_user="volunteer",
    )
    eligibility = await calculate(
        w["db"],
        w["settings"].model_copy(
            update={
                "onboarding_allow_independent_volunteers": True,
                "onboarding_consent_policy": "NONE",
            }
        ),
        w["users"]["volunteer"],
    )
    assert eligibility.profile_complete and eligibility.eligible_for_participation
    directory = await flows.call(w, "GET", "/admin/volunteers?search=Pema%20Dorji")
    assert len(directory) == 1
    assert directory[0]["middle_name"] == "Dorji" and directory[0]["last_name"] is None


async def test_single_name_coordinator_application_still_works(workflow):
    w = workflow
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"first_name": "Pema", "middle_name": "Dorji", "last_name": None},
        as_user="applicant",
    )
    org = await flows.organization(w)
    result = await flows.call(
        w,
        "POST",
        "/coordinator-applications",
        {
            "application_type": "ORGANIZATION",
            "organization_id": org["id"],
            "reason": "Single-name applicant",
            "designation": "Teacher",
        },
        as_user="applicant",
        expected=201,
    )
    assert result["status"] == "PENDING"


async def test_optional_name_limits_and_invalid_types_are_enforced():
    base = {
        "email": "names@example.com",
        "username": "names",
        "password": "long-names-password",
        "first_name": "Pema",
    }
    for model in (VolunteerRegister, BasicAccountRegister):
        for field in ("middle_name", "last_name"):
            for value in ("X" * 101, 123, ["Dorji"]):
                with pytest.raises(ValidationError):
                    model(**base, **{field: value})
    for field in ("middle_name", "last_name"):
        for value in ("X" * 101, 123, ["Dorji"]):
            with pytest.raises(ValidationError):
                PersonalProfileUpdate(**{field: value})
