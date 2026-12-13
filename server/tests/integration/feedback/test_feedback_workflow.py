import csv
import io
import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.users.models import User, UserStatus


@pytest.mark.asyncio
async def test_feedback_submission_publish_analytics_and_export_workflow(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
):
    from app.main import app

    user = User(
        email=f"feedback-{uuid.uuid4()}@example.com",
        username=f"feedback_{uuid.uuid4().hex[:12]}",
        password_hash="synthetic-test-hash",
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
    )
    db_session.add(user)
    await db_session.flush()
    volunteer = WorkflowActor(
        user.id,
        frozenset({"feedback.submit", "feedback.delete_own"}),
        frozenset({"USER"}),
        True,
        volunteer_enrolled=True,
    )
    admin = WorkflowActor(
        user.id,
        frozenset(
            {
                "feedback.view",
                "feedback.export",
                "feedback.delete",
                "feedback.settings.manage",
            }
        ),
        frozenset({"ADMIN"}),
        True,
    )

    app.dependency_overrides[get_actor] = lambda: volunteer
    form_response = await api_client.get("/api/v1/feedback/form")
    assert form_response.status_code == 200
    form = form_response.json()["data"]
    assert form["has_submitted"] is False
    required_questions = [
        question for question in form["questions"] if question["is_required"]
    ]
    assert any(question["metric_key"] == "OVERALL" for question in required_questions)
    overall_question = next(
        question
        for question in required_questions
        if question["metric_key"] == "OVERALL"
    )
    assert form["questions"][0] == overall_question
    assert overall_question["rating_style"] == "FACES"
    written_question = next(
        question
        for question in form["questions"]
        if question["question_type"] == "TEXT"
    )
    selected_questions = required_questions + [written_question]
    answers = [
        {
            "question_id": question["id"],
            **(
                {"rating_value": 4}
                if question["question_type"] == "RATING"
                else {"text_value": "Useful feedback about VMIS 2.0!"}
            ),
        }
        for question in selected_questions
    ]
    submit_response = await api_client.post(
        "/api/v1/feedback/submissions",
        json={
            "form_version_id": form["id"],
            "request_id": str(uuid.uuid4()),
            "answers": answers,
        },
    )
    assert submit_response.status_code == 201
    submission_id = submit_response.json()["data"]["id"]
    assert (await api_client.get("/api/v1/feedback/form")).json()["data"][
        "has_submitted"
    ] is True

    own_listing = await api_client.get("/api/v1/feedback/submissions/me")
    assert own_listing.status_code == 200
    assert own_listing.json()["data"][0]["status"] == "SUBMITTED"
    own_detail = await api_client.get(
        f"/api/v1/feedback/submissions/me/{submission_id}"
    )
    assert own_detail.status_code == 200

    rapid = await api_client.post(
        "/api/v1/feedback/submissions",
        json={
            "form_version_id": form["id"],
            "request_id": str(uuid.uuid4()),
            "answers": answers,
        },
    )
    assert rapid.status_code == 429
    assert int(rapid.headers["Retry-After"]) > 0

    other_user = User(
        email=f"feedback-other-{uuid.uuid4()}@example.com",
        username=f"feedback_other_{uuid.uuid4().hex[:10]}",
        password_hash="synthetic-test-hash",
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
    )
    db_session.add(other_user)
    await db_session.flush()
    authenticated_user = WorkflowActor(
        other_user.id, frozenset(), frozenset({"USER"}), True
    )
    app.dependency_overrides[get_actor] = lambda: authenticated_user
    other_form = await api_client.get("/api/v1/feedback/form")
    assert other_form.status_code == 200
    assert other_form.json()["data"]["has_submitted"] is False
    html_payload = "<script>alert('x')</script> remains plain feedback text"
    other_answers = [
        {
            **answer,
            **({"text_value": html_payload} if "text_value" in answer else {}),
        }
        for answer in answers
    ]
    other_submit = await api_client.post(
        "/api/v1/feedback/submissions",
        json={
            "form_version_id": form["id"],
            "request_id": str(uuid.uuid4()),
            "answers": other_answers,
        },
    )
    assert other_submit.status_code == 201
    assert other_submit.json()["data"]["role_code"] == "AUTHENTICATED_USER"
    assert any(
        answer["text_value"] == html_payload
        for answer in other_submit.json()["data"]["answers"]
        if answer["text_value"] is not None
    )
    assert (
        await api_client.get(f"/api/v1/feedback/submissions/me/{submission_id}")
    ).status_code == 404
    assert (
        await api_client.get(f"/api/v1/admin/feedback/submissions/{submission_id}")
    ).status_code == 403
    assert (
        await api_client.put(
            f"/api/v1/feedback/submissions/me/{submission_id}", json={}
        )
    ).status_code == 405
    assert (
        await api_client.delete(f"/api/v1/feedback/submissions/me/{submission_id}")
    ).status_code == 403

    app.dependency_overrides[get_actor] = lambda: admin
    listing = await api_client.get("/api/v1/admin/feedback/submissions")
    assert listing.status_code == 200
    assert any(row["id"] == submission_id for row in listing.json()["data"])
    analytics = await api_client.get("/api/v1/admin/feedback/analytics")
    assert analytics.status_code == 200
    assert analytics.json()["data"]["average_overall"] == 4
    csv_response = await api_client.get("/api/v1/admin/feedback/export?format=csv")
    assert csv_response.status_code == 200
    exported = csv.DictReader(io.StringIO(csv_response.content.decode("utf-8-sig")))
    row = next(row for row in exported if row["submission_id"] == submission_id)
    assert row[overall_question["prompt"]] == "4"
    assert row[written_question["prompt"]] == "Useful feedback about VMIS 2.0!"

    settings = (await api_client.get("/api/v1/admin/feedback/settings")).json()["data"]
    assert settings["questions"][0]["rating_style"] == "FACES"
    questions = [
        {
            key: value
            for key, value in question.items()
            if key not in ("id", "has_answers")
        }
        for question in settings["questions"]
    ] + [
        {
            "question_key": str(uuid.uuid4()),
            "question_type": "TEXT",
            "prompt": "What should we improve next?",
            "is_required": False,
            "is_active": True,
            "position": len(settings["questions"]) + 1,
            "text_limit": 500,
            "metric_key": None,
        },
        {
            "question_key": str(uuid.uuid4()),
            "question_type": "CHECKBOX",
            "prompt": "Which areas?",
            "is_required": False,
            "is_active": True,
            "position": len(settings["questions"]) + 2,
            "options": ["Search", "Navigation"],
        },
    ]
    questions[0]["rating_style"] = None
    saved = await api_client.put(
        "/api/v1/admin/feedback/settings",
        json={"expected_version": settings["editable_version"], "questions": questions},
    )
    assert saved.status_code == 200
    restyled = saved.json()["data"]["questions"][0]
    assert restyled["rating_style"] is None
    assert restyled["question_key"] == overall_question["question_key"]
    draft_version = saved.json()["data"]["editable_version"]
    published = await api_client.post(
        f"/api/v1/admin/feedback/settings/publish?expected_version={draft_version}"
    )
    assert published.status_code == 200

    app.dependency_overrides[get_actor] = lambda: volunteer
    stale = await api_client.post(
        "/api/v1/feedback/submissions",
        json={
            "form_version_id": form["id"],
            "request_id": str(uuid.uuid4()),
            "answers": answers,
        },
    )
    assert stale.status_code == 409
    current = await api_client.get("/api/v1/feedback/form")
    assert current.status_code == 200
    assert current.json()["data"]["has_submitted"] is False
    assert any(
        question["prompt"] == "What should we improve next?"
        for question in current.json()["data"]["questions"]
    )
    checkbox = next(
        question
        for question in current.json()["data"]["questions"]
        if question["question_type"] == "CHECKBOX"
    )
    assert checkbox["options"] == ["Search", "Navigation"]

    app.dependency_overrides[get_actor] = lambda: admin
    analytics = (await api_client.get("/api/v1/admin/feedback/analytics")).json()[
        "data"
    ]
    assert any(
        rating["question_key"] == overall_question["question_key"]
        and rating["distribution"]["4"] == 2
        for rating in analytics["ratings"]
    )
    historical = await api_client.get(
        f"/api/v1/admin/feedback/submissions/{submission_id}"
    )
    assert historical.status_code == 200
    assert historical.json()["data"]["form_version"] == form["version"]

    deleted = await api_client.delete(
        f"/api/v1/admin/feedback/submissions/{submission_id}"
    )
    assert deleted.status_code == 204
    assert (
        await api_client.delete(f"/api/v1/admin/feedback/submissions/{submission_id}")
    ).status_code == 404
    refreshed = await api_client.get("/api/v1/admin/feedback/analytics")
    assert refreshed.json()["data"]["total_submissions"] == 1

    app.dependency_overrides[get_actor] = lambda: authenticated_user
    own_id = other_submit.json()["data"]["id"]
    assert (
        await api_client.delete(f"/api/v1/feedback/submissions/me/{own_id}")
    ).status_code == 403
    owner_with_delete = WorkflowActor(
        other_user.id,
        frozenset({"feedback.delete_own"}),
        frozenset({"USER"}),
        True,
    )
    app.dependency_overrides[get_actor] = lambda: owner_with_delete
    assert (
        await api_client.delete(f"/api/v1/feedback/submissions/me/{own_id}")
    ).status_code == 204
