"""Profile edits reuse affiliations and eligibility selects approved relationships."""

import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.modules.onboarding.services.common import now
from app.modules.organizations.models import OrganizationMembership
from app.modules.users.models import User
from app.modules.users.services.profile_catalogs import synchronize_profile
from app.modules.volunteers.services.eligibility import calculate
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest.mark.parametrize("selected_status", ["ACTIVE", "PENDING"])
async def test_profile_promotes_existing_secondary_affiliation_without_duplicates(
    workflow, selected_status
):
    w = workflow
    db = w["db"]
    user = await db.get(User, w["users"]["volunteer"])
    await db.refresh(user, ["profile"])
    primary_org = await flows.organization(w, name="Previous primary organization")
    selected_org = await flows.organization(w, name="Selected secondary organization")
    untouched_org = await flows.organization(w, name="Unchanged secondary organization")
    primary = OrganizationMembership(
        user_id=user.id,
        organization_id=uuid.UUID(primary_org["id"]),
        status="ACTIVE",
        is_primary=True,
        joined_at=now(),
    )
    selected = OrganizationMembership(
        user_id=user.id,
        organization_id=uuid.UUID(selected_org["id"]),
        status=selected_status,
        is_primary=False,
        joined_at=now() if selected_status == "ACTIVE" else None,
        approved_by_user_id=w["users"]["admin"]
        if selected_status == "ACTIVE"
        else None,
    )
    untouched = OrganizationMembership(
        user_id=user.id,
        organization_id=uuid.UUID(untouched_org["id"]),
        status="ACTIVE",
        is_primary=False,
    )
    db.add_all([primary, selected, untouched])
    await db.commit()
    selected_id, reviewed_by = selected.id, selected.approved_by_user_id
    data = SimpleNamespace(
        country="Bhutan",
        dzongkhag="Sarpang",
        gewog="Samtenling",
        chiwog="Samthenthang",
        qualification=None,
        volunteer_term="1 Year",
        organization=selected_org["name"],
    )
    await synchronize_profile(db, user, data)
    await db.commit()
    rows = list(
        await db.scalars(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user.id
            )
        )
    )
    assert len(rows) == 3
    assert selected.id == selected_id and selected.is_primary
    assert selected.status == selected_status
    assert selected.approved_by_user_id == reviewed_by
    assert primary.status == "LEFT" and not primary.is_primary and primary.left_at
    assert untouched.status == "ACTIVE" and not untouched.is_primary
    # Repeating the same edit cannot create another row or reset approval.
    await synchronize_profile(db, user, data)
    await db.commit()
    assert (
        len(
            list(
                await db.scalars(
                    select(OrganizationMembership).where(
                        OrganizationMembership.user_id == user.id
                    )
                )
            )
        )
        == 3
    )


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
