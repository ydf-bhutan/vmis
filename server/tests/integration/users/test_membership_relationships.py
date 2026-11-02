"""Profile edits reuse affiliations and eligibility selects approved relationships."""

import uuid
from datetime import timedelta

from app.modules.onboarding.services.common import now
from app.modules.organizations.models import OrganizationMembership
from app.modules.volunteers.services.eligibility import calculate
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_portfolio_personal_edits_do_not_modify_affiliations(workflow):
    w = workflow
    org = await flows.organization(w)
    member = OrganizationMembership(
        user_id=w["users"]["volunteer"],
        organization_id=uuid.UUID(org["id"]),
        status="ACTIVE",
        is_primary=True,
    )
    w["db"].add(member)
    await w["db"].commit()
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/personal",
        {"address_text": "Updated address"},
        as_user="volunteer",
    )
    await w["db"].refresh(member)
    assert member.status == "ACTIVE" and member.is_primary


async def test_eligibility_prefers_active_primary_over_newer_pending_affiliation(
    workflow,
):
    w = workflow
    db = w["db"]
    active_org = await flows.organization(w, name="Approved affiliation")
    pending_org = await flows.organization(w, name="Pending affiliation")
    db.add_all(
        [
            OrganizationMembership(
                user_id=w["users"]["volunteer"],
                organization_id=uuid.UUID(active_org["id"]),
                status="ACTIVE",
                is_primary=True,
                created_at=now() - timedelta(days=1),
            ),
            OrganizationMembership(
                user_id=w["users"]["volunteer"],
                organization_id=uuid.UUID(pending_org["id"]),
                status="PENDING",
                is_primary=True,
                created_at=now(),
            ),
        ]
    )
    await db.commit()
    eligibility = await calculate(db, w["settings"], w["users"]["volunteer"])
    assert eligibility.organization_membership_status == "ACTIVE"
    assert "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE" not in eligibility.blocking_reasons
    # Other prerequisites still apply; affiliation selection does not verify consent.
    assert "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED" in eligibility.blocking_reasons
