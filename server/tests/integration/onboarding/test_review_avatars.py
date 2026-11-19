"""Reviewer avatars follow the exact membership/consent scope and current owner."""

import hashlib
import uuid

from sqlalchemy import select

from app.modules.coordinators.models import OrganizationCoordinatorAssignment
from app.modules.files.models import FileUploadSession
from app.modules.onboarding.services.common import now
from app.modules.users.models import User, UserProfile, UserStatus
from tests.support import onboarding as flows
from tests.support.images import image_bytes

pytestmark = flows.pytestmark


async def avatar(w, user="volunteer"):
    body = image_bytes()
    uploaded = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "avatar.png",
            "content_type": "image/png",
            "size_bytes": len(body),
            "purpose": "USER_AVATAR",
            "checksum_sha256": hashlib.sha256(body).hexdigest(),
        },
        as_user=user,
        expected=201,
    )
    session = await w["db"].get(
        FileUploadSession, uuid.UUID(uploaded["upload_session_id"])
    )
    w["storage"].put(
        "vmis-private",
        session.upload_object_key,
        body,
        "image/png",
        {"file-id": uploaded["file_id"]},
    )
    await flows.call(w, "POST", f"/files/uploads/{session.id}/complete", as_user=user)
    await flows.call(
        w, "PATCH", "/me/avatar", {"file_id": uploaded["file_id"]}, as_user=user
    )
    return uploaded["file_id"]


async def records(w):
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": org["id"]},
        as_user="volunteer",
    )
    member = (
        await flows.call(
            w, "GET", "/me/organization-memberships?current=true", as_user="volunteer"
        )
    )[0]
    consent = await flows.consent(w, org["id"])
    return org, member, consent


def paths(member, consent):
    return [
        f"/coordinator/organization-memberships/{member['id']}/avatar-url",
        f"/coordinator/volunteer-consents/{consent['id']}/avatar-url",
        f"/admin/volunteer-consents/{consent['id']}/avatar-url",
    ]


async def test_review_avatars_use_the_applicants_photo_and_batched_list_metadata(
    workflow,
):
    w = workflow
    _org, member, consent = await records(w)
    own = await avatar(w, "applicant")
    target = await avatar(w)
    assert target != own
    for path in paths(member, consent):
        assert (await flows.call(w, "GET", path, as_user="applicant"))[
            "file_id"
        ] == target
    for path in [
        "/coordinator/organization-memberships",
        "/coordinator/volunteer-consents",
    ]:
        assert (await flows.call(w, "GET", path, as_user="applicant"))[0][
            "avatar_file_id"
        ] == target
    detail = await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{member['id']}",
        as_user="applicant",
    )
    assert detail["avatar_file_id"] == detail["applicant"]["avatar_file_id"] == target
    detail = await flows.call(
        w,
        "GET",
        f"/coordinator/volunteer-consents/{consent['id']}",
        as_user="applicant",
    )
    assert detail["avatar_file_id"] == detail["applicant"]["avatar_file_id"] == target


async def test_missing_applicant_avatar_never_returns_the_reviewers_photo(workflow):
    w = workflow
    _org, member, consent = await records(w)
    await avatar(w, "applicant")
    for path in paths(member, consent):
        assert await flows.call(w, "GET", path, as_user="applicant") is None


async def test_avatar_scope_is_rechecked_after_assignment_ends(workflow):
    w = workflow
    _org, member, consent = await records(w)
    await avatar(w)
    assignment = await w["db"].scalar(
        select(OrganizationCoordinatorAssignment).where(
            OrganizationCoordinatorAssignment.user_id == w["users"]["applicant"]
        )
    )
    assignment.is_active = False
    assignment.ended_at = now()
    await w["db"].commit()
    for path in paths(member, consent):
        await flows.call(
            w,
            "GET",
            path,
            as_user="applicant",
            expected=404 if "organization-memberships" in path else 403,
        )


async def test_reviewer_avatar_scope_does_not_cross_organizations(workflow):
    w = workflow
    _org, member, consent = await records(w)
    other = await flows.organization(w, "Other avatar organization")
    await flows.approve_coordinator(w, other["id"], as_user="other_applicant")
    await avatar(w)
    for path in paths(member, consent):
        await flows.call(
            w,
            "GET",
            path,
            as_user="other_applicant",
            expected=404 if "organization-memberships" in path else 403,
        )


async def test_avatar_link_is_always_the_current_owned_photo(workflow):
    w = workflow
    _org, member, consent = await records(w)
    first = await avatar(w)
    second = await avatar(w)
    assert first != second
    for path in paths(member, consent):
        assert (await flows.call(w, "GET", path, as_user="applicant"))[
            "file_id"
        ] == second
    foreign = await avatar(w, "other_volunteer")
    profile = await w["db"].get(UserProfile, w["users"]["volunteer"])
    profile.profile_image_file_id = uuid.UUID(foreign)
    await w["db"].commit()
    for path in paths(member, consent):
        await flows.call(w, "GET", path, as_user="applicant", expected=404)


async def test_retained_requests_do_not_expose_deleted_user_avatars(workflow):
    w = workflow
    _org, member, consent = await records(w)
    await avatar(w)
    user = await w["db"].get(User, w["users"]["volunteer"])
    user.deleted_at = now()
    user.status = UserStatus.DEACTIVATED
    user.deleted_by_user_id = w["users"]["admin"]
    user.deletion_reason = "Review avatar privacy test"
    await w["db"].commit()
    for path in paths(member, consent):
        assert await flows.call(w, "GET", path, as_user="applicant") is None


async def test_directory_avatars_follow_the_owning_directory(workflow):
    w = workflow
    await records(w)
    photo = await avatar(w)
    volunteer_id = str(w["users"]["volunteer"])
    coordinator_id = str(w["users"]["applicant"])
    coordinator_photo = await avatar(w, "applicant")
    for path in (
        f"/users/{volunteer_id}/avatar-url",
        f"/admin/volunteers/{volunteer_id}/avatar-url",
        f"/coordinator/volunteers/{volunteer_id}/avatar-url",
    ):
        assert (await flows.call(w, "GET", path))["file_id"] == photo
    assert (
        await flows.call(w, "GET", f"/admin/coordinators/{coordinator_id}/avatar-url")
    )["file_id"] == coordinator_photo
    assert (await flows.call(w, "GET", f"/users/{volunteer_id}"))[
        "avatar_file_id"
    ] == photo
    volunteers = await flows.call(w, "GET", "/admin/volunteers")
    assert (
        next(row for row in volunteers if row["user_id"] == volunteer_id)[
            "avatar_file_id"
        ]
        == photo
    )
    coordinator_profile = await w["db"].get(UserProfile, w["users"]["applicant"])
    coordinator_profile.first_name = "Pema"
    coordinator_profile.middle_name = "Dorji"
    coordinator_profile.last_name = None
    await w["db"].commit()
    matching = await flows.call(w, "GET", "/admin/coordinators?search=Pema%20Dorji")
    assert (
        next(row for row in matching if row["id"] == coordinator_id)["full_name"]
        == "Pema Dorji"
    )
    coordinators = await flows.call(w, "GET", "/admin/coordinators")
    coordinator_user = await w["db"].get(User, w["users"]["applicant"])
    assert (
        next(row for row in coordinators if row["id"] == coordinator_id)[
            "account_status"
        ]
        == coordinator_user.status.value
    )
    assert (
        next(row for row in coordinators if row["id"] == coordinator_id)[
            "avatar_file_id"
        ]
        == coordinator_photo
    )
    await flows.call(
        w, "GET", f"/admin/coordinators/{volunteer_id}/avatar-url", expected=404
    )
    await flows.call(
        w, "GET", f"/users/{volunteer_id}/avatar-url", as_user="volunteer", expected=403
    )
    await flows.call(
        w,
        "GET",
        f"/admin/coordinators/{coordinator_id}/avatar-url",
        as_user="volunteer",
        expected=403,
    )
    await flows.call(
        w,
        "GET",
        f"/coordinator/volunteers/{volunteer_id}/avatar-url",
        as_user="other_applicant",
        expected=403,
    )
