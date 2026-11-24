"""Private draft persistence, ownership, optimistic concurrency and submission."""

import uuid

import pytest
from sqlalchemy import func, select

from app.modules.coordinators.models import (
    CoordinatorApplication,
    CoordinatorApplicationDraft,
)
from app.modules.files.models import File
from app.modules.onboarding.models import WorkflowEvent
from app.modules.roles.models import UserRole
from tests.support.onboarding import call, organization, ready_document

pytestmark = pytest.mark.asyncio
BASE = "/me/coordinator-application-drafts"


async def test_drafts_resume_privately_without_submitting_or_notifying_reviewers(
    workflow,
):
    w = workflow
    draft = await call(w, "POST", BASE + "/cluster", as_user="applicant")
    payload = {
        "version": draft["version"],
        "step": "scope",
        "data": {"firstName": "Saved", "phone": "17", "reason": "In progress"},
    }
    saved = await call(w, "PUT", BASE + "/" + draft["id"], payload, as_user="applicant")
    assert saved["version"] == 2 and saved["step"] == "scope"
    assert saved["data"]["phone"] == "17"
    resumed = await call(w, "POST", BASE + "/cluster", as_user="applicant")
    assert resumed["id"] == draft["id"] and resumed["data"]["firstName"] == "Saved"
    assert len(await call(w, "GET", BASE, as_user="applicant")) == 1
    assert await call(w, "GET", BASE, as_user="other_volunteer") == []
    await call(
        w,
        "PUT",
        BASE + "/" + draft["id"],
        payload,
        as_user="other_volunteer",
        expected=404,
    )
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(CoordinatorApplication)
            .where(CoordinatorApplication.applicant_user_id == w["users"]["applicant"])
        )
        == 0
    )
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(WorkflowEvent)
            .where(WorkflowEvent.topic == "coordinator_application.REVIEW_REQUIRED")
        )
        == 0
    )
    second = await call(w, "POST", BASE + "/dzongkhag", as_user="applicant")
    assert second["id"] != draft["id"]


async def test_stale_saves_do_not_overwrite_and_drafts_reject_credentials(workflow):
    w = workflow
    draft = await call(w, "POST", BASE + "/cluster", as_user="applicant")
    payload = {"version": 1, "step": "details", "data": {"firstName": "First save"}}
    await call(w, "PUT", BASE + "/" + draft["id"], payload, as_user="applicant")
    await call(
        w,
        "PUT",
        BASE + "/" + draft["id"],
        {**payload, "data": {"firstName": "Stale"}},
        as_user="applicant",
        expected=409,
    )
    for forbidden in (
        "password",
        "email",
        "username",
        "confirmPassword",
        "roles",
        "status",
    ):
        await call(
            w,
            "PUT",
            BASE + "/" + draft["id"],
            {**payload, "version": 2, "data": {forbidden: "never persisted"}},
            as_user="applicant",
            expected=422,
        )
    saved = (await call(w, "GET", BASE, as_user="applicant"))[0]
    assert saved["data"]["firstName"] == "First save" and saved["version"] == 2
    # Character limits must also work for multibyte text within the JSON byte cap.
    await call(
        w,
        "PUT",
        BASE + "/" + draft["id"],
        {
            "version": 2,
            "step": "application",
            "data": {"reason": "\U0001f331" * 4000, "experience": "\U0001f331" * 4000},
        },
        as_user="applicant",
    )


async def test_discard_is_owner_only_and_checks_the_current_version(workflow):
    w = workflow
    draft = await call(w, "POST", BASE + "/cluster", as_user="applicant")
    route = BASE + "/" + draft["id"]
    await call(
        w, "DELETE", route + "?version=1", as_user="other_volunteer", expected=404
    )
    await call(w, "DELETE", route + "?version=2", as_user="applicant", expected=409)
    await call(w, "DELETE", route + "?version=1", as_user="applicant")
    assert await call(w, "GET", BASE, as_user="applicant") == []


async def test_draft_documents_are_owned_ready_and_retained_across_sessions(workflow):
    w = workflow
    draft = await call(w, "POST", BASE + "/cluster", as_user="applicant")
    own_file = await ready_document(w, "applicant", "COORDINATOR_DOCUMENT")
    foreign_file = await ready_document(w, "other_volunteer", "COORDINATOR_DOCUMENT")
    payload = {
        "version": 1,
        "step": "application",
        "data": {},
        "supporting_file_id": foreign_file,
    }
    await call(
        w, "PUT", BASE + "/" + draft["id"], payload, as_user="applicant", expected=404
    )
    saved = await call(
        w,
        "PUT",
        BASE + "/" + draft["id"],
        {**payload, "supporting_file_id": own_file},
        as_user="applicant",
    )
    assert saved["supporting_file_id"] == own_file
    assert saved["file_names"]["supporting_file_id"] == "test.pdf"
    file = await w["db"].get(File, uuid.UUID(own_file), populate_existing=True)
    assert not file.is_temporary and file.expires_at is None
    restored = await call(w, "POST", BASE + "/cluster", as_user="applicant")
    assert restored["supporting_file_id"] == own_file


async def test_submission_consumes_only_current_owned_draft_and_does_not_grant_roles(
    workflow,
):
    w = workflow
    org = await organization(w)
    draft = await call(w, "POST", BASE + "/cluster", as_user="applicant")
    owner = w["users"]["applicant"]
    before = list(
        await w["db"].scalars(select(UserRole.role_id).where(UserRole.user_id == owner))
    )
    payload = {
        "draft_id": draft["id"],
        "draft_version": 2,
        "application_type": "ORGANIZATION",
        "organization_id": org["id"],
        "designation": "Coordinator",
        "reason": "Serve our community",
        "supporting_file_id": await ready_document(
            w, "applicant", "COORDINATOR_DOCUMENT"
        ),
        "psea_certificate_file_id": await ready_document(
            w, "applicant", "COORDINATOR_DOCUMENT"
        ),
    }
    await call(
        w,
        "POST",
        "/coordinator-applications",
        payload,
        as_user="applicant",
        expected=409,
    )
    await call(
        w,
        "POST",
        "/coordinator-applications",
        {**payload, "draft_version": 1},
        as_user="other_volunteer",
        expected=404,
    )
    submitted = await call(
        w,
        "POST",
        "/coordinator-applications",
        {**payload, "draft_version": 1},
        as_user="applicant",
        expected=201,
    )
    assert submitted["status"] == "PENDING"
    assert (
        await w["db"].get(
            CoordinatorApplicationDraft, uuid.UUID(draft["id"]), populate_existing=True
        )
        is None
    )
    after = list(
        await w["db"].scalars(select(UserRole.role_id).where(UserRole.user_id == owner))
    )
    assert before == after
    assert (await call(w, "POST", BASE + "/cluster", as_user="applicant"))[
        "id"
    ] != draft["id"]
