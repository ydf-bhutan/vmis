"""Real HTTP, migrated PostgreSQL and private storage adapters for evidence review."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import delete, select

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    OrganizationCoordinatorAssignment,
)
from app.modules.emails.services.reviewers import reviewers
from app.modules.notifications.services.dispatch import dispatch_event
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.organizations.models import OrganizationMembership
from app.modules.portfolio_records.models import (
    PortfolioRecordAction,
    PortfolioReviewPolicy,
)
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import assign_account_role
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def evidence(workflow):
    w = workflow
    w["skill"] = await flows.call(
        w,
        "POST",
        "/skills",
        {"name": "First aid", "description": "Safety training"},
        expected=201,
    )
    w["category"] = await flows.call(
        w,
        "POST",
        "/achievement-categories",
        {"name": "Test leadership", "entry_limit": 2},
        expected=201,
    )
    return w


async def payload(w, kind="SKILL", *, as_user="volunteer"):
    document = await flows.ready_document(w, as_user, purpose="PORTFOLIO_EVIDENCE")
    return {
        "kind": kind,
        "skill_id": w["skill"]["id"] if kind == "SKILL" else None,
        "category_id": w["category"]["id"] if kind == "ACHIEVEMENT" else None,
        "title": "First aid" if kind == "SKILL" else "Youth leadership award",
        "description": "Completed assessed training",
        "issuer": "Test Academy",
        "achieved_on": "2025-01-12",
        "document_file_id": document,
        "request_id": str(uuid.uuid4()),
    }


async def submit(w, data=None, *, as_user="volunteer"):
    return await flows.call(
        w,
        "POST",
        "/me/portfolio-records",
        data or await payload(w, as_user=as_user),
        as_user=as_user,
        expected=201,
    )


async def decide(
    w, row, action="approve", *, as_user="admin", expected=200, comment=None
):
    return await flows.call(
        w,
        "POST",
        f"/portfolio-records/{row['id']}/decision",
        {"version": row["version"], "action": action, "comment": comment},
        as_user=as_user,
        expected=expected,
    )


POLICY_ENDPOINT = "/admin/portfolio-review-settings"


async def test_missing_policy_fails_closed_without_promoting_evidence(evidence):
    from app.modules.files.models import File

    w = evidence
    data = await payload(w)
    await w["db"].execute(
        delete(PortfolioReviewPolicy).where(PortfolioReviewPolicy.kind == "SKILL")
    )
    await w["db"].commit()
    await flows.call(
        w, "GET", "/me/portfolio-records/policy", as_user="volunteer", expected=503
    )
    await flows.call(
        w, "POST", "/me/portfolio-records", data, as_user="volunteer", expected=503
    )
    file = await w["db"].get(File, uuid.UUID(data["document_file_id"]))
    assert file.is_temporary is True


async def configure_policy(w, kind, *, required=True, destination="COORDINATOR"):
    current = await flows.call(w, "GET", POLICY_ENDPOINT)
    data = {
        "policies": [
            {
                key: p[key]
                for key in (
                    "kind",
                    "verification_required",
                    "review_destination",
                    "version",
                )
            }
            for p in current["policies"]
        ]
    }
    for p in data["policies"]:
        if p["kind"] == kind:
            p.update(verification_required=required, review_destination=destination)
    return await flows.call(w, "PUT", POLICY_ENDPOINT, data)


async def test_policy_permissions_versions_validation_and_atomic_updates(evidence):
    w = evidence
    current = await flows.call(w, "GET", POLICY_ENDPOINT)
    assert all(
        p["verification_required"] and p["review_destination"] == "COORDINATOR"
        for p in current["policies"]
    )
    await flows.call(w, "GET", POLICY_ENDPOINT, as_user="volunteer", expected=403)
    clean = {
        "policies": [
            {
                k: p[k]
                for k in (
                    "kind",
                    "verification_required",
                    "review_destination",
                    "version",
                )
            }
            for p in current["policies"]
        ]
    }
    await flows.call(
        w, "PUT", POLICY_ENDPOINT, clean, as_user="volunteer", expected=403
    )
    await flows.call(
        w,
        "PUT",
        POLICY_ENDPOINT,
        {"policies": [clean["policies"][0]] * 2},
        expected=422,
    )
    changed = await configure_policy(w, "SKILL", required=False, destination="ADMIN")
    assert next(p for p in changed["policies"] if p["kind"] == "SKILL")["version"] == 2
    clean["policies"][0]["verification_required"] = False
    await flows.call(w, "PUT", POLICY_ENDPOINT, clean, expected=409)
    latest = await flows.call(w, "GET", POLICY_ENDPOINT)
    assert (
        next(p for p in latest["policies"] if p["kind"] == "ACHIEVEMENT")[
            "verification_required"
        ]
        is True
    )


@pytest.mark.parametrize("kind", ["SKILL", "ACHIEVEMENT"])
async def test_no_verification_publishes_without_claiming_review_and_preserves_limits(
    evidence, kind
):
    w = evidence
    await configure_policy(w, kind, required=False)
    row = await submit(w, await payload(w, kind))
    assert row["status"] == "PUBLISHED" and row["verification_required"] is False
    assert row["reviewed_at"] is None and row["policy_version"] == 2
    profile = await flows.call(w, "GET", "/me/portfolio", as_user="volunteer")
    assert profile["approved_records"] == []
    assert profile["profile_records"][0]["is_verified"] is False
    assert profile["profile_records"][0]["title"] == row["title"]
    assert profile["profile_records"][0]["description"] == (
        row["description"] if kind == "ACHIEVEMENT" else None
    )
    assert (
        await w["db"].scalar(
            select(WorkflowEvent.id).where(
                WorkflowEvent.topic == "portfolio_record.REVIEW_REQUIRED",
                WorkflowEvent.payload["entity_id"].astext == row["id"],
            )
        )
        is None
    )
    assert [a["action"] for a in row["actions"]] == ["PUBLISHED"]
    await decide(w, row, expected=409)
    other_kind = "ACHIEVEMENT" if kind == "SKILL" else "SKILL"
    assert (await submit(w, await payload(w, other_kind)))["status"] == "PENDING"
    if kind == "SKILL":
        await flows.call(
            w,
            "POST",
            "/me/portfolio-records",
            await payload(w),
            as_user="volunteer",
            expected=409,
        )
    else:
        second = await payload(w, kind)
        await submit(w, second)
        await flows.call(
            w,
            "POST",
            "/me/portfolio-records",
            {**second, "request_id": str(uuid.uuid4())},
            as_user="volunteer",
            expected=409,
        )


async def test_existing_pending_keeps_policy_but_resubmission_uses_current_policy(
    evidence,
):
    w = evidence
    initial_data = await payload(w)
    row = await submit(w, initial_data)
    await configure_policy(w, "SKILL", required=False, destination="ADMIN")
    retried = await submit(w, initial_data)
    assert retried["id"] == row["id"] and retried["status"] == "PENDING"
    returned = await decide(
        w, row, "request_revision", comment="Attach a legible certificate"
    )
    await configure_policy(w, "SKILL", required=False, destination="ADMIN")
    previous = await flows.call(
        w, "GET", f"/me/portfolio-records/{row['id']}", as_user="volunteer"
    )
    assert (
        previous["status"] == "REVISION_REQUIRED"
        and previous["policy_version"] == 1
        and previous["review_destination"] == "COORDINATOR"
    )
    data = await payload(w)
    data.pop("request_id")
    data["version"] = returned["version"]
    updated = await flows.call(
        w,
        "PUT",
        f"/me/portfolio-records/{row['id']}/resubmit",
        data,
        as_user="volunteer",
    )
    assert updated["status"] == "PUBLISHED" and updated["policy_version"] == 2
    assert updated["review_comment"] is None
    await configure_policy(w, "SKILL", required=True)
    assert (
        await flows.call(
            w, "GET", f"/me/portfolio-records/{row['id']}", as_user="volunteer"
        )
    )["status"] == "PUBLISHED"


@pytest.mark.parametrize(
    "destination,cluster_allowed,area_allowed",
    [
        ("ADMIN", False, False),
        ("ORGANIZATION_COORDINATOR", True, False),
        ("AREA_COORDINATOR", False, True),
        ("COORDINATOR", True, True),
    ],
)
async def test_policy_controls_scope_documents_and_notification_routing(
    evidence, destination, cluster_allowed, area_allowed
):
    w = evidence
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await flows.member(w, org["id"])
    area_role = await w["db"].scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    await assign_account_role(w["db"], w["users"]["other_applicant"], area_role)
    assignment = AdministrativeAreaCoordinatorAssignment(
        user_id=w["users"]["other_applicant"],
        administrative_area_id=uuid.UUID(w["area"]),
        started_at=now(),
        is_active=True,
        source="ADMIN_MANUAL",
    )
    w["db"].add(assignment)
    await w["db"].commit()
    await configure_policy(w, "SKILL", destination=destination)
    row = await submit(w)
    for user, allowed in [
        ("applicant", cluster_allowed),
        ("other_applicant", area_allowed),
    ]:
        await flows.call(
            w,
            "GET",
            f"/portfolio-records/{row['id']}",
            as_user=user,
            expected=200 if allowed else 404,
        )
        await flows.call(
            w,
            "GET",
            f"/portfolio-records/{row['id']}/document-url",
            as_user=user,
            expected=200 if allowed else 404,
        )
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "portfolio_record.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == row["id"],
        )
    )
    recipients = {u.id for u in await reviewers(w["db"], event, w["settings"])}
    if destination == "ADMIN":
        assert (
            w["users"]["admin"] in recipients
            and w["users"]["applicant"] not in recipients
            and w["users"]["other_applicant"] not in recipients
        )
    elif destination == "AREA_COORDINATOR":
        assert (
            w["users"]["other_applicant"] in recipients
            and w["users"]["applicant"] not in recipients
        )
    else:
        assert (
            w["users"]["applicant"] in recipients
            and w["users"]["other_applicant"] not in recipients
        )
    # National reviewers can always override; saved routing is not rewritten by a later change.
    await configure_policy(
        w, "SKILL", destination="ADMIN" if destination != "ADMIN" else "COORDINATOR"
    )
    assert (await flows.call(w, "GET", f"/portfolio-records/{row['id']}"))[
        "review_destination"
    ] == destination
    if cluster_allowed:
        await decide(w, row, as_user="applicant")
    elif area_allowed:
        await decide(w, row, as_user="other_applicant")
    else:
        await decide(w, row)


@pytest.mark.parametrize(
    "destination", ["COORDINATOR", "ORGANIZATION_COORDINATOR", "AREA_COORDINATOR"]
)
async def test_missing_coordinator_falls_back_to_admin_and_coordinator_claims_still_use_admin(
    evidence, destination
):
    w = evidence
    await configure_policy(w, "SKILL", destination=destination)
    row = await submit(w)
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "portfolio_record.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == row["id"],
        )
    )
    assert w["users"]["admin"] in {
        u.id for u in await reviewers(w["db"], event, w["settings"])
    }
    await flows.approve_coordinator(w, (await flows.organization(w))["id"])
    owner_policy = await flows.call(
        w, "GET", "/me/portfolio-records/policy", as_user="applicant"
    )
    assert all(p["review_destination"] == "ADMIN" for p in owner_policy["policies"])
    coordinator_claim = await submit(
        w, await payload(w, as_user="applicant"), as_user="applicant"
    )
    assert coordinator_claim["review_destination"] == "ADMIN"


async def test_approved_only_profile_and_private_preview(evidence):
    w = evidence
    row = await submit(w)
    profile = await flows.call(w, "GET", "/me/portfolio", as_user="volunteer")
    assert profile["approved_records"] == []
    await flows.call(
        w,
        "GET",
        f"/me/portfolio-records/{row['id']}/document-url",
        as_user="other_volunteer",
        expected=404,
    )
    await flows.call(
        w,
        "GET",
        f"/portfolio-records/{row['id']}/document-url",
        as_user="volunteer",
        expected=403,
    )
    preview = await flows.call(
        w,
        "GET",
        f"/me/portfolio-records/{row['id']}/document-url?preview=true",
        as_user="volunteer",
    )
    assert preview["file_id"] == row["document_file_id"]
    approved = await decide(w, row)
    assert approved["status"] == "APPROVED"
    profile = await flows.call(w, "GET", "/me/portfolio", as_user="volunteer")
    assert [r["title"] for r in profile["approved_records"]] == ["First aid"]
    assert {a["action"] for a in approved["actions"]} == {"SUBMITTED", "APPROVED"}
    await decide(w, row, expected=409)
    await flows.call(
        w,
        "POST",
        f"/me/portfolio-records/{row['id']}/withdraw",
        {"version": approved["version"]},
        as_user="volunteer",
    )
    assert (await flows.call(w, "GET", "/me/portfolio", as_user="volunteer"))[
        "approved_records"
    ] == []


async def test_revision_rejection_resubmission_retains_evidence_and_sanitizes_notes(
    evidence,
):
    w = evidence
    data = await payload(w)
    row = await submit(w, data)
    await decide(w, row, "request_revision", expected=422)
    returned = await decide(
        w,
        row,
        "request_revision",
        comment="<p>Please attach a legible certificate.</p><script>alert(1)</script>",
    )
    assert "<script" not in (returned["review_comment_html"] or "")
    data.pop("request_id")
    data["version"] = returned["version"]
    data["document_file_id"] = await flows.ready_document(
        w, "volunteer", purpose="PORTFOLIO_EVIDENCE"
    )
    resubmitted = await flows.call(
        w,
        "PUT",
        f"/me/portfolio-records/{row['id']}/resubmit",
        data,
        as_user="volunteer",
    )
    assert resubmitted["status"] == "PENDING" and resubmitted["review_comment"] is None
    actions = list(
        await w["db"].scalars(
            select(PortfolioRecordAction).where(
                PortfolioRecordAction.record_id == uuid.UUID(row["id"])
            )
        )
    )
    assert len({a.document_file_id for a in actions}) == 2
    rejected = await decide(
        w, resubmitted, "reject", comment="The certificate does not match this skill."
    )
    assert rejected["status"] == "REJECTED"
    assert (await flows.call(w, "GET", "/me/portfolio", as_user="volunteer"))[
        "approved_records"
    ] == []


async def test_catalog_evidence_ownership_duplicates_and_idempotency(evidence):
    w = evidence
    data = await payload(w)
    bad = {
        **data,
        "document_file_id": await flows.ready_document(
            w, "other_volunteer", purpose="PORTFOLIO_EVIDENCE"
        ),
    }
    await flows.call(
        w, "POST", "/me/portfolio-records", bad, as_user="volunteer", expected=404
    )
    bad = {
        **data,
        "document_file_id": await flows.ready_document(
            w, "volunteer", purpose="GUARDIAN_CONSENT"
        ),
    }
    await flows.call(
        w, "POST", "/me/portfolio-records", bad, as_user="volunteer", expected=422
    )
    row = await submit(w, data)
    assert (await submit(w, data))["id"] == row["id"]
    await flows.call(
        w,
        "POST",
        "/me/portfolio-records",
        {**data, "request_id": str(uuid.uuid4())},
        as_user="volunteer",
        expected=409,
    )
    await flows.call(
        w,
        "POST",
        "/me/portfolio-records",
        {**data, "request_id": str(uuid.uuid4()), "skill_id": str(uuid.uuid4())},
        as_user="other_volunteer",
        expected=422,
    )
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/participation",
        {"skills": ["Unreviewed"]},
        as_user="volunteer",
        expected=422,
    )


async def test_category_limit_counts_open_and_approved_and_cannot_be_lowered(evidence):
    w = evidence
    data = await payload(w, "ACHIEVEMENT")
    row = await submit(w, data)
    await decide(w, row)
    second = await submit(
        w, {**data, "request_id": str(uuid.uuid4()), "title": "Second award"}
    )
    await flows.call(
        w,
        "POST",
        "/me/portfolio-records",
        {**data, "request_id": str(uuid.uuid4()), "title": "Third award"},
        as_user="volunteer",
        expected=409,
    )
    await flows.call(
        w,
        "PUT",
        f"/achievement-categories/{w['category']['id']}",
        {"name": "Test leadership", "entry_limit": 1},
        expected=409,
    )
    options = await flows.call(
        w, "GET", "/me/portfolio-records/options/categories", as_user="volunteer"
    )
    assert next(c for c in options if c["id"] == w["category"]["id"])["used"] == 2
    await flows.call(
        w,
        "POST",
        f"/me/portfolio-records/{second['id']}/withdraw",
        {"version": second["version"]},
        as_user="volunteer",
    )
    await submit(
        w, {**data, "request_id": str(uuid.uuid4()), "title": "Replacement award"}
    )


async def test_live_coordinator_scope_admin_override_and_coordinators_require_admin(
    evidence,
):
    w = evidence
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await flows.member(w, org["id"])
    row = await submit(w)
    detail = await flows.call(
        w, "GET", f"/portfolio-records/{row['id']}", as_user="applicant"
    )
    assert detail["can_review"]
    await flows.call(
        w,
        "GET",
        f"/portfolio-records/{row['id']}",
        as_user="other_applicant",
        expected=403,
    )
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "portfolio_record.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == row["id"],
        )
    )
    recipient_ids = {u.id for u in await reviewers(w["db"], event, w["settings"])}
    assert w["users"]["applicant"] in recipient_ids
    count, done = await dispatch_event(w["db"], event, w["settings"])
    assert count >= 1 and done
    approved = await decide(w, row, as_user="applicant")
    assert approved["status"] == "APPROVED"
    row = await submit(w, await payload(w, "ACHIEVEMENT"))
    # A coordinator's personal claims are never reviewable by another scoped coordinator.
    own = await submit(w, await payload(w, as_user="applicant"), as_user="applicant")
    assert (
        await flows.call(w, "GET", f"/portfolio-records/{own['id']}", as_user="admin")
    )["can_review"]
    await decide(w, own, as_user="applicant", expected=404)
    await decide(w, own)
    assignment = await w["db"].scalar(
        select(OrganizationCoordinatorAssignment).where(
            OrganizationCoordinatorAssignment.user_id == w["users"]["applicant"]
        )
    )
    assignment.is_active = False
    assignment.ended_at = now()
    await w["db"].commit()
    await flows.call(
        w, "GET", f"/portfolio-records/{row['id']}", as_user="applicant", expected=404
    )
    await flows.call(
        w,
        "GET",
        f"/portfolio-records/{row['id']}/document-url",
        as_user="applicant",
        expected=404,
    )
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "portfolio_record.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == row["id"],
        )
    )
    assert w["users"]["applicant"] not in {
        u.id for u in await reviewers(w["db"], event, w["settings"])
    }
    await decide(w, row)


async def test_admin_cannot_self_approve_and_future_achievement_is_rejected(evidence):
    w = evidence
    own = ("ADMIN", "portfolio.add_own")
    await flows.set_permission(w, *own, True)
    data = await payload(w, "ACHIEVEMENT", as_user="admin")
    await flows.call(
        w,
        "POST",
        "/me/portfolio-records",
        {**data, "achieved_on": "2999-01-01"},
        expected=422,
    )
    try:
        row = await submit(w, data, as_user="admin")
        await decide(w, row, expected=403)
    finally:
        await flows.set_permission(w, *own, False)


async def test_coordinator_applicant_evidence_requires_national_review(evidence):
    w = evidence
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await flows.approve_coordinator(w, as_user="other_applicant", area=True)
    w["db"].add(
        OrganizationMembership(
            user_id=w["users"]["other_applicant"],
            organization_id=uuid.UUID(org["id"]),
            status="ACTIVE",
            is_primary=True,
        )
    )
    await w["db"].commit()
    row = await submit(
        w, await payload(w, as_user="other_applicant"), as_user="other_applicant"
    )
    await flows.call(
        w, "GET", f"/portfolio-records/{row['id']}", as_user="applicant", expected=404
    )
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "portfolio_record.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == row["id"],
        )
    )
    recipients = {u.id for u in await reviewers(w["db"], event, w["settings"])}
    assert (
        w["users"]["admin"] in recipients and w["users"]["applicant"] not in recipients
    )
    assert (await decide(w, row))["status"] == "APPROVED"


@pytest.mark.parametrize(
    "bad",
    [{"entry_limit": 0}, {"entry_limit": 21}, {"entry_limit": 2.5}, {"name": " "}],
)
async def test_category_validation_and_permissions(evidence, bad):
    w = evidence
    await flows.call(
        w,
        "POST",
        "/achievement-categories",
        {"name": "Invalid", "entry_limit": 3, **bad},
        expected=422,
    )
    await flows.call(
        w,
        "POST",
        "/achievement-categories",
        {"name": "No access", "entry_limit": 3},
        as_user="volunteer",
        expected=403,
    )


async def test_category_status_update_preserves_other_fields(evidence):
    path = f"/achievement-categories/{evidence['category']['id']}"
    original = await flows.call(evidence, "GET", path)
    await flows.call(
        evidence,
        "PATCH",
        f"{path}/status",
        {"is_active": False},
        as_user="volunteer",
        expected=403,
    )
    updated = await flows.call(
        evidence, "PATCH", f"{path}/status", {"is_active": False}
    )
    assert updated == {**original, "is_active": False}
    assert await flows.call(evidence, "GET", path) == updated
