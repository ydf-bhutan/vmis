"""Single-name registrations and optional last-name profile workflows."""

import uuid

import pytest

from app.modules.auth.services.security import create_access_token
from app.modules.users.models import User, UserProfile
from app.modules.volunteers.services.eligibility import calculate
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest.mark.parametrize(
    "optional",
    [
        {},
        {"last_name": None},
        {"last_name": "  "},
    ],
)
async def test_registration_accepts_omitted_null_and_blank_last_name(
    workflow, optional
):
    w = workflow
    row = await flows.call(
        w,
        "POST",
        "/auth/register",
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
    assert "middle_name" not in row
    identifier = uuid.UUID(row["id"])
    profile = await w["db"].get(UserProfile, identifier)
    assert profile.last_name is None
    user = await w["db"].get(User, identifier)
    user.email_verified_at = flows.now()
    await w["db"].commit()
    w["headers"]["single"] = {
        "Authorization": "Bearer " + create_access_token(identifier, w["settings"])
    }
    identity = await flows.call(w, "GET", "/auth/me", as_user="single")
    assert identity["full_name"] == "Pema"
    detail = await flows.call(w, "GET", "/me/profile", as_user="single")
    assert detail["last_name"] is None


async def test_profile_clear_preserve_creation_and_first_name_requirement(workflow):
    w = workflow
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"first_name": "Pema", "last_name": "  Dorji  "},
        as_user="volunteer",
    )
    identity = await flows.call(w, "GET", "/auth/me", as_user="volunteer")
    assert identity["full_name"] == "Pema Dorji"
    result = await flows.call(
        w, "PATCH", "/me/profile", {"phone": "+97517234567"}, as_user="volunteer"
    )
    assert result["last_name"] == "Dorji"
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"last_name": "  "},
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
        {"last_name": "Dorji"},
        as_user="applicant",
        expected=422,
    )
    result = await flows.call(
        w, "PATCH", "/me/profile", {"first_name": "Pema"}, as_user="applicant"
    )
    assert result["first_name"] == "Pema" and result["last_name"] is None


async def test_single_name_eligibility_and_full_name_directory_search(workflow):
    w = workflow
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"first_name": "Pema", "last_name": None},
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
    await flows.call(
        w, "PATCH", "/me/profile", {"last_name": "Dorji"}, as_user="volunteer"
    )
    directory = await flows.call(w, "GET", "/admin/volunteers?search=Pema%20Dorji")
    assert len(directory) == 1
    assert directory[0]["first_name"] == "Pema"
    assert directory[0]["last_name"] == "Dorji"
    assert "email" not in directory[0]


async def test_single_name_coordinator_application_still_works(workflow):
    w = workflow
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"first_name": "Pema", "last_name": None},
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
            "supporting_file_id": await flows.ready_document(
                w, "applicant", "COORDINATOR_DOCUMENT"
            ),
        },
        as_user="applicant",
        expected=201,
    )
    assert result["status"] == "PENDING"


async def test_user_search_finds_split_names_and_accounts_without_profiles(workflow):
    from app.modules.users.repositories.users import list_managed_users
    from app.shared import PaginationParams

    w = workflow
    profile = await w["db"].get(UserProfile, w["users"]["applicant"])
    profile.first_name, profile.last_name = "Purna", "Bdr"
    profile.full_name = "Different display name"
    other = await w["db"].get(User, w["users"]["other_applicant"])
    other.username = "profileless-coordinator-search"
    other_profile = await w["db"].get(UserProfile, other.id)
    await w["db"].delete(other_profile)
    await w["db"].commit()

    async def search(term):
        rows, _ = await list_managed_users(
            w["db"],
            PaginationParams(),
            term,
            None,
            None,
            None,
            None,
            "created_at",
            "desc",
        )
        return {row.id for row in rows}

    assert w["users"]["applicant"] in await search("Purna")
    assert other.id in await search("profileless-coordinator-search")
    assert other.id in await search(other.email)
