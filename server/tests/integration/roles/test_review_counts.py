"""Number cards on list pages: same people, same records as the list they filter."""

import uuid

import pytest

from app.modules.coordinators.models import OrganizationCoordinatorAssignment
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.skills.models.skill import Skill
from app.modules.testimonials.models import Testimonial
from app.modules.users.models import UserProfile, UserStatus
from app.modules.volunteers.models import VolunteerApplication, VolunteerConsent
from tests.integration.roles.test_permission_access import access  # noqa: F401
from tests.support.two_areas import NOW, build_area

pytestmark = pytest.mark.asyncio

REVIEW = ("PENDING", "REVISION_REQUIRED", "APPROVED", "REJECTED")
API = "/api/v1"
# list path: (statuses on its cards, its status filter, other parameters of the page)
PAGES = {
    "/coordinator/organization-memberships": (
        ("PENDING", "REVISION_REQUIRED", "ACTIVE", "REJECTED"),
        "status",
        "",
    ),
    "/admin/organization-registration-requests": (REVIEW, "status", ""),
    "/admin/coordinator-applications": (REVIEW, "review_status", ""),
    "/admin/volunteer-applications": (
        ("PENDING", "APPROVED", "REJECTED"),
        "status",
        "",
    ),
    "/admin/volunteer-consents": (
        ("PENDING", "REVISION_REQUIRED", "VERIFIED", "REJECTED"),
        "status",
        "",
    ),
    "/coordinator/volunteer-consents": (
        ("PENDING", "REVISION_REQUIRED", "VERIFIED", "REJECTED"),
        "status",
        "",
    ),
    "/portfolio-records": (REVIEW, "status", "kind=SKILL"),
    "/events/certificate-requests": (
        ("PENDING", "FAILED", "ISSUED", "REJECTED"),
        "status",
        "",
    ),
    "/admin/organizations": (("ACTIVE", "SUSPENDED", "ARCHIVED"), "status", ""),
    "/admin/testimonials": (
        ("PENDING", "PUBLISHED", "UNPUBLISHED", "REJECTED"),
        "status",
        "",
    ),
}


async def _records(access, area):  # noqa: F811
    """One more person per area, whose records have been decided in other ways."""
    db = access.session
    for status in ("REVISION_REQUIRED", "REJECTED", "ACTIVE", "LEFT"):
        person = await access.user(role=await access.system_role("USER"))
        db.add(
            OrganizationMembership(
                user_id=person.id, organization_id=area.org.id, status=status
            )
        )
    person = await access.user(role=await access.system_role("USER"))
    document = File(
        bucket="test",
        object_key=uuid.uuid4().hex,
        original_filename="evidence.pdf",
        mime_type="application/pdf",
        detected_mime_type="application/pdf",
        size_bytes=128,
        status=FileStatus.READY,
        verified_at=NOW,
        is_temporary=False,
        purpose="CONSENT_DOCUMENT",
        uploaded_by_user_id=person.id,
    )
    skill = Skill(name=f"Skill {uuid.uuid4().hex}")
    db.add_all([document, skill])
    for status in ("SUSPENDED", "ARCHIVED"):
        db.add(
            Organization(
                name=f"{status} {uuid.uuid4().hex}",
                organization_type_id=area.org_type,
                status=status,
                location_id=area.dzongkhag,
            )
        )
    await db.flush()
    db.add_all(
        [
            OrganizationMembership(
                user_id=person.id,
                organization_id=area.org.id,
                status="PENDING",
                is_primary=True,
            ),
            OrganizationRegistrationRequest(
                applicant_user_id=person.id,
                organization_name="Returned request",
                organization_type_id=area.org_type,
                location_id=area.dzongkhag,
                status="REVISION_REQUIRED",
            ),
            VolunteerApplication(user_id=person.id, status="REJECTED", reviewed_at=NOW),
            VolunteerConsent(
                volunteer_user_id=person.id,
                organization_id=area.org.id,
                guardian_name="Guardian",
                guardian_relationship="Parent",
                guardian_phone="+97517123456",
                document_file_id=document.id,
                status="VERIFIED",
            ),
            PortfolioRecord(
                user_id=area.volunteer.id,
                request_id=uuid.uuid4(),
                kind="SKILL",
                skill_id=skill.id,
                title="Returned skill",
                verification_required=True,
                review_destination="COORDINATOR",
                policy_version=1,
                status="REVISION_REQUIRED",
                document_file_id=area.portfolio.document_file_id,
            ),
            Testimonial(
                title="Collected story",
                experience_description="Experience",
                lessons_learned="Lessons",
                author_name="Someone",
                author_role="Volunteer",
                created_by_user_id=person.id,
                consent_confirmed_at=NOW,
                status="PUBLISHED",
            ),
        ]
    )
    # An approved application whose PSEA certificate has not been reviewed yet.
    area.application.status = "APPROVED"
    await db.commit()


async def test_counts_equal_the_list_for_everyone_who_opens_it(access):  # noqa: F811
    inside = await build_area(access, "INSIDE", 0)
    outside = await build_area(access, "OUTSIDE", 1)
    await _records(access, inside)
    await _records(access, outside)
    people = {
        "admin": await access.user(role=await access.system_role("ADMIN")),
        "cluster": inside.cluster,
        "dzongkhag": inside.dzongkhag_coordinator,
        "volunteer": inside.volunteer,
    }
    totals, problems = {}, []
    for person, user in people.items():
        async with access.signed_in(user) as request:
            for path, (statuses, name, page) in PAGES.items():
                listed = await request("GET", f"{API}{path}?{page}")
                summary = await request("GET", f"{API}{path}/summary?{page}")
                if listed.status_code != 200:
                    if summary.status_code != listed.status_code:
                        problems.append((person, path, summary.status_code))
                    continue
                if summary.headers.get("cache-control") != "no-store":
                    problems.append((person, path, "cached"))
                assert summary.status_code == 200, (path, summary.text)
                counts = summary.json()["data"]
                assert tuple(counts) == statuses, path
                for status in statuses:
                    rows = await request(
                        "GET", f"{API}{path}?{page}&{name}={status}&page_size=1"
                    )
                    total = rows.json()["meta"]["total_items"]
                    if counts[status] != total:
                        problems.append((person, path, status, counts[status], total))
                totals[person, path] = sum(counts.values())
    assert problems == []
    # A volunteer reviews nothing; coordinators count fewer records than staff.
    assert not [key for key in totals if key[0] == "volunteer"]
    members = "/coordinator/organization-memberships"
    assert totals["cluster", members] == totals["admin", members] / 2 == 6
    consents = "/coordinator/volunteer-consents"
    assert 0 < totals["cluster", consents] < totals["admin", consents]
    assert all(totals["admin", path] for path in PAGES)


async def test_membership_counts_of_one_organization(access):  # noqa: F811
    inside = await build_area(access, "INSIDE", 0)
    outside = await build_area(access, "OUTSIDE", 1)
    path = f"{API}/coordinator/organization-memberships/summary?organization_id="
    async with access.signed_in(inside.cluster) as request:
        own = (await request("GET", f"{path}{inside.org.id}")).json()["data"]
        other = (await request("GET", f"{path}{outside.org.id}")).json()["data"]
    assert (own["PENDING"], own["ACTIVE"]) == (1, 1)
    assert set(other.values()) == {0}


async def test_coordinator_counts_equal_the_list(access):  # noqa: F811
    inside = await build_area(access, "INSIDE", 0)
    outside = await build_area(access, "OUTSIDE", 1)
    admin = await access.user(role=await access.system_role("ADMIN"))
    # One person holds both types, two accounts cannot be used, one term has ended.
    access.session.add(
        OrganizationCoordinatorAssignment(
            user_id=inside.dzongkhag_coordinator.id,
            organization_id=inside.org.id,
            started_at=NOW,
            source="ADMIN_MANUAL",
        )
    )
    inside.cluster.status = UserStatus.DEACTIVATED
    outside.cluster.status = UserStatus.SUSPENDED
    inside.org_assignment.is_active = False
    inside.org_assignment.ended_at = NOW
    await access.session.commit()

    path = f"{API}/admin/coordinators"
    filters = {
        "INACTIVE": "account_status=INACTIVE",
        "ORGANIZATION": "assignment_type=ORGANIZATION",
        "ADMINISTRATIVE_AREA": "assignment_type=ADMINISTRATIVE_AREA",
    }
    found = {}
    async with access.signed_in(admin) as request:
        for active in ("true", "false"):
            summary = await request("GET", f"{path}/summary?active={active}")
            counts = summary.json()["data"]
            assert tuple(counts) == tuple(filters)
            for name, query in filters.items():
                rows = await request("GET", f"{path}?active={active}&{query}")
                assert counts[name] == rows.json()["meta"]["total_items"], name
            found[active] = counts
            rows = await request(
                "GET", f"{path}?active={active}&account_status=INACTIVE&page_size=100"
            )
            listed = {row["id"] for row in rows.json()["data"]}
            assert (str(inside.cluster.id) in listed) == (active == "false")
            assert (str(outside.cluster.id) in listed) == (active == "true")
    assert found["true"]["ORGANIZATION"] >= 2
    assert found["true"]["ADMINISTRATIVE_AREA"] >= 2
    async with access.signed_in(inside.dzongkhag_coordinator) as request:
        assert (await request("GET", f"{path}/summary")).status_code == 403


async def test_volunteer_counts_equal_the_list(access):  # noqa: F811
    inside = await build_area(access, "INSIDE", 0)
    await build_area(access, "OUTSIDE", 1)
    admin = await access.user(role=await access.system_role("ADMIN"))
    # Inside the area: an unusable account and someone without an address or a group.
    inside.volunteer.status = UserStatus.SUSPENDED
    alone = await access.user(role=await access.system_role("VOLUNTEER"))
    alone.volunteer_enrolled_at = NOW
    profile = await access.session.get(UserProfile, inside.volunteer.id)
    profile.location_id = None
    await access.session.commit()

    filters = {
        "NO_ADDRESS": "missing=ADDRESS",
        "NO_ORGANIZATION": "missing=ORGANIZATION",
        "INACTIVE": "account_status=INACTIVE",
        "ACTIVE": "account_status=ACTIVE",
    }
    found = {}
    for user, path in (
        (admin, f"{API}/admin/volunteers"),
        (inside.cluster, f"{API}/coordinator/volunteers"),
        (inside.dzongkhag_coordinator, f"{API}/coordinator/volunteers"),
    ):
        async with access.signed_in(user) as request:
            counts = (await request("GET", f"{path}/summary")).json()["data"]
            assert tuple(counts) == tuple(filters)
            for name, query in filters.items():
                rows = (await request("GET", f"{path}?{query}&page_size=100")).json()
                assert counts[name] == rows["meta"]["total_items"], name
                listed = {row["user_id"] for row in rows["data"]}
                if name == "NO_ORGANIZATION":
                    assert (str(alone.id) in listed) == (user is admin)
                if name in ("NO_ADDRESS", "INACTIVE"):
                    assert str(inside.volunteer.id) in listed
            found[user.id] = counts
    assert found[inside.cluster.id]["NO_ORGANIZATION"] == 0
    assert found[inside.cluster.id]["INACTIVE"] == 1
    async with access.signed_in(alone) as request:
        path = f"{API}/coordinator/volunteers/summary"
        assert (await request("GET", path)).status_code == 403
