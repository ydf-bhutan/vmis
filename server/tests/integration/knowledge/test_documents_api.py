import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.modules.audit.models import AuditOutbox
from app.modules.files.models import File
from app.modules.knowledge.models import (
    KnowledgeDocument,
    KnowledgeJob,
    KnowledgeSection,
    KnowledgeVersion,
)
from app.modules.knowledge.repositories.search import FoundSection
from app.modules.knowledge.services.search import SearchResult
from app.modules.roles.models import Role
from app.shared.dates import business_today
from tests.support import onboarding as flows
from tests.support.knowledge import TEXT, body, call, mark_ready, upload

pytestmark = flows.pytestmark


async def jobs(w, document):
    rows = await w["db"].scalars(
        select(KnowledgeJob)
        .where(KnowledgeJob.document_id == uuid.UUID(document["id"]))
        .order_by(KnowledgeJob.kind)
        .execution_options(populate_existing=True)
    )
    return {(row.kind, row.status, row.generation) for row in rows}


async def test_a_file_is_read_reviewed_published_archived_and_restored(workflow):
    w = workflow
    file_id = await upload(w)
    document = await call(w, "POST", "", body(file_id=file_id), expected=201)
    assert document["status"] == "PROCESSING"
    assert document["latest_version"]["file_name"] == "handbook.md"
    assert document["published_version_id"] is None
    assert await jobs(w, document) == {("PROCESS", "PENDING", 1)}

    path = f"/{document['id']}"
    version = document["latest_version"]["id"]
    await call(w, "POST", path + "/publish", {"version_id": version}, expected=409)
    await mark_ready(w, document)
    assert (await call(w, "GET", path))["status"] == "READY_TO_REVIEW"
    sections = await call(w, "GET", f"{path}/versions/{version}/sections")
    assert sections[0]["headings"] == ["Reports"]

    published = await call(w, "POST", path + "/publish", {"version_id": version})
    assert published["status"] == "PUBLISHED"
    assert published["published_version_id"] == version
    assert ("INDEX", "PENDING", 1) in await jobs(w, document)
    # Publishing the same version again changes nothing.
    await call(w, "POST", path + "/publish", {"version_id": version})
    assert ("INDEX", "PENDING", 1) in await jobs(w, document)

    assert (await call(w, "POST", path + "/archive"))["status"] == "ARCHIVED"
    await call(w, "PUT", path, body(title="Changed"), expected=409)
    await call(w, "POST", path + "/archive", expected=409)
    assert (await call(w, "POST", path + "/restore"))["status"] == "PUBLISHED"
    await call(w, "POST", path + "/restore", expected=409)

    download = await call(w, "GET", f"{path}/versions/{version}/download")
    assert download["download_url"]
    actions = set(
        await w["db"].scalars(
            select(AuditOutbox.payload["action"].astext).where(
                AuditOutbox.payload["entity_type"].astext == "knowledge_document"
            )
        )
    )
    assert actions == {
        "knowledge_document_created",
        "knowledge_document_published",
        "knowledge_document_archived",
        "knowledge_document_restored",
    }


async def test_a_replacement_keeps_the_published_version_until_it_is_published(
    workflow,
):
    w = workflow
    document = await call(w, "POST", "", body(content=TEXT), expected=201)
    path = f"/{document['id']}"
    first = await mark_ready(w, document)
    await call(w, "POST", path + "/publish", {"version_id": first})

    newer = TEXT + "\nThe deadline moved to the 7th.\n"
    replaced = await call(
        w,
        "POST",
        path + "/versions",
        {"content": newer, "expected_version_id": first},
        expected=201,
    )
    assert replaced["status"] == "PUBLISHED"
    assert replaced["published_version_id"] == first
    assert [item["number"] for item in replaced["versions"]] == [2, 1]
    second = replaced["latest_version"]["id"]
    article = await call(w, "GET", f"{path}/versions/{second}/text")
    assert article["content"] == newer.strip()

    # Someone still looking at the first version cannot overwrite the second.
    await call(
        w,
        "POST",
        path + "/versions",
        {"content": TEXT + "\nMy own change.\n", "expected_version_id": first},
        expected=409,
    )
    # An article stays an article.
    await call(
        w,
        "POST",
        path + "/versions",
        {"file_id": await upload(w, b"# Another file\n\nWith text.\n")},
        expected=422,
    )


async def file_document(w):
    """A file of three pages that was read."""
    document = await call(w, "POST", "", body(file_id=await upload(w)), expected=201)
    version_id = await mark_ready(w, document)
    version = await w["db"].get(KnowledgeVersion, uuid.UUID(version_id))
    version.page_count = 3
    await w["db"].execute(
        update(KnowledgeSection)
        .where(KnowledgeSection.version_id == version.id)
        .values(page_start=2, page_end=3)
    )
    await w["db"].commit()
    return document, f"/{document['id']}/versions", version_id


async def test_the_text_of_a_file_is_corrected_in_a_new_version(workflow):
    w = workflow
    document, path, first = await file_document(w)
    await call(w, "POST", f"/{document['id']}/publish", {"version_id": first})
    text = (await call(w, "GET", f"{path}/{first}/text"))["content"]
    assert text == (
        "<!-- pages 2-3 -->\n\n# Reports\n\nReports are due on the 5th of every month."
    )

    # Windows line ends and a character PostgreSQL cannot store do no harm.
    changed = text.replace("5th", "7th").replace("\n", "\r\n") + "\x00"
    saved = await call(
        w,
        "POST",
        f"{path}/{first}/text",
        {"content": changed, "expected_version_id": first},
        expected=201,
    )
    # Vimo keeps answering from the file until the correction is published.
    assert saved["status"] == "PUBLISHED" and saved["published_version_id"] == first
    latest = saved["latest_version"]
    assert latest["corrected"] and latest["number"] == 2
    assert not saved["versions"][1]["corrected"]
    assert (latest["file_name"], latest["page_count"]) == ("handbook.md", 3)
    listed = (await call(w, "GET"))[0]["latest_version"]
    assert (listed["corrected"], listed["file_name"]) == (True, "handbook.md")
    download = await call(w, "GET", f"{path}/{latest['id']}/download")
    assert download["download_url"]
    stored = (await call(w, "GET", f"{path}/{latest['id']}/text"))["content"]
    assert stored == text.replace("5th", "7th")

    # A correction of the correction still belongs to the same file.
    again = await call(
        w,
        "POST",
        f"{path}/{latest['id']}/text",
        {
            "content": stored.replace("7th", "9th"),
            "expected_version_id": latest["id"],
        },
        expected=201,
    )
    newest = await w["db"].get(
        KnowledgeVersion, uuid.UUID(again["latest_version"]["id"])
    )
    assert str(newest.original_version_id) == first
    actions = list(
        await w["db"].scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["action"].astext
                == "knowledge_document_text_corrected"
            )
        )
    )
    assert len(actions) == 2 and "9th" not in str(actions)

    await call(w, "DELETE", f"/{document['id']}", expected=204)
    assert await w["db"].scalar(select(func.count(KnowledgeVersion.id))) == 0


async def test_a_correction_never_overwrites_or_invents(workflow):
    w = workflow
    _, path, first = await file_document(w)
    text = (await call(w, "GET", f"{path}/{first}/text"))["content"]
    target = f"{path}/{first}/text"

    async def refused(content, status, **changes):
        data = {"content": content, "expected_version_id": first, **changes}
        await call(w, "POST", target, data, expected=status)

    await refused(text + "\n", 409)
    await refused(text.replace("2-3", "2-4") + " More.", 422)
    await refused(text, 422, expected_version_id=None)
    await refused("Too short", 422)
    await refused("a" * 1_000_001, 422)
    await refused(text, 422, original_version_id=first)
    await call(w, "GET", f"{path}/{uuid.uuid4()}/text", expected=404)

    newer = text + " Send them by email."
    await refused(newer, 201)
    # Someone who still looks at the first version has to reload.
    await refused(text + " Something else.", 409)

    article = await call(w, "POST", "", body(title="Other", content=TEXT), expected=201)
    version = article["latest_version"]["id"]
    await call(
        w,
        "POST",
        f"/{article['id']}/versions/{version}/text",
        {"content": TEXT + "More.", "expected_version_id": version},
        expected=422,
    )
    # A version of another document is not reachable through this one.
    await call(w, "GET", f"{path}/{version}/text", expected=404)


async def test_text_can_be_corrected_only_after_it_was_read(workflow):
    w = workflow
    document = await call(w, "POST", "", body(file_id=await upload(w)), expected=201)
    version = document["latest_version"]["id"]
    await call(w, "GET", f"/{document['id']}/versions/{version}/text", expected=409)


async def test_the_same_source_is_not_added_twice(workflow):
    w = workflow
    document = await call(w, "POST", "", body(content=TEXT), expected=201)
    response = await w["client"].post(
        "/api/v1/knowledge/documents",
        json=body(title="A copy", content=TEXT),
        headers=w["headers"]["admin"],
    )
    assert response.status_code == 409
    assert "Volunteer handbook" in response.json()["detail"]
    await call(
        w,
        "POST",
        f"/{document['id']}/versions",
        {"content": TEXT},
        expected=409,
    )
    assert await w["db"].scalar(select(func.count(KnowledgeDocument.id))) == 1


async def test_a_new_title_rebuilds_the_searchable_text(workflow):
    w = workflow
    document = await call(w, "POST", "", body(content=TEXT), expected=201)
    path = f"/{document['id']}"
    await mark_ready(w, document)
    await call(w, "PUT", path, body(category="POLICIES"))
    assert await jobs(w, document) == {("PROCESS", "PENDING", 1)}
    updated = await call(w, "PUT", path, body(title="Handbook 2027"))
    assert updated["title"] == "Handbook 2027"
    assert await jobs(w, document) == {("PROCESS", "PENDING", 2)}


async def test_a_failed_version_can_be_tried_again(workflow):
    w = workflow
    document = await call(w, "POST", "", body(content=TEXT), expected=201)
    version = await w["db"].get(
        KnowledgeVersion, uuid.UUID(document["latest_version"]["id"])
    )
    version.status, version.error_code = "FAILED", "NO_TEXT"
    await w["db"].commit()
    path = f"/{document['id']}"
    assert (await call(w, "GET", path))["status"] == "NEEDS_ATTENTION"
    retried = await call(w, "POST", f"{path}/versions/{version.id}/retry")
    assert retried["status"] == "PROCESSING"
    assert await jobs(w, document) == {("PROCESS", "PENDING", 2)}
    await call(w, "POST", f"{path}/versions/{version.id}/retry", expected=409)


async def test_deleting_removes_text_and_file_but_keeps_the_title(workflow):
    w = workflow
    file_id = await upload(w)
    document = await call(w, "POST", "", body(file_id=file_id), expected=201)
    version = await mark_ready(w, document)
    path = f"/{document['id']}"
    await call(w, "POST", path + "/publish", {"version_id": version})
    await call(w, "DELETE", path, expected=204)
    await call(w, "GET", path, expected=404)
    assert await call(w, "GET") == []

    db = w["db"]
    db.expire_all()
    assert await db.scalar(select(func.count(KnowledgeVersion.id))) == 0
    assert await db.scalar(select(func.count(KnowledgeSection.id))) == 0
    row = await db.get(KnowledgeDocument, uuid.UUID(document["id"]))
    assert row.title == "Volunteer handbook" and row.deleted_at
    file = await db.get(File, uuid.UUID(file_id))
    assert file.status == "DELETED" and file.is_temporary
    # Only the clean-up of the search index is left to do.
    assert await jobs(w, document) == {("INDEX", "PENDING", 2)}
    # The same file may be added again after deletion.
    await call(w, "POST", "", body(file_id=await upload(w)), expected=201)


async def test_the_audience_is_checked_and_listed(workflow):
    w = workflow
    role = await w["db"].scalar(select(Role).where(Role.code == "VOLUNTEER"))
    restricted = body(content=TEXT, access_all=False, role_ids=[str(role.id)])
    document = await call(w, "POST", "", restricted, expected=201)
    assert [item["name"] for item in document["roles"]] == [role.name]
    for change in (
        {"access_all": False, "role_ids": []},
        {"access_all": True, "role_ids": [str(role.id)]},
        {"access_all": False, "role_ids": [str(uuid.uuid4())]},
    ):
        await call(w, "PUT", f"/{document['id']}", body(**change), expected=422)
    opened = await call(w, "PUT", f"/{document['id']}", body())
    assert opened["access_all"] and opened["roles"] == []


async def test_list_filters_match_what_the_page_shows(workflow):
    w = workflow
    ready = await call(w, "POST", "", body(content=TEXT), expected=201)
    version = await mark_ready(w, ready)
    await call(
        w,
        "POST",
        "",
        body(title="100% policy_text", category="POLICIES", content=TEXT + "More."),
        expected=201,
    )

    async def titles(query):
        response = await w["client"].get(
            "/api/v1/knowledge/documents?" + query, headers=w["headers"]["admin"]
        )
        assert response.status_code == 200, response.text
        return [item["title"] for item in response.json()["data"]]

    assert await titles("status=PROCESSING") == ["100% policy_text"]
    assert await titles("status=READY_TO_REVIEW") == ["Volunteer handbook"]
    assert await titles("category=POLICIES&kind=ARTICLE") == ["100% policy_text"]
    assert await titles("search=100%25") == ["100% policy_text"]
    assert await titles("search=y_t") == ["100% policy_text"]
    assert await titles("sort_by=title&sort_order=asc") == [
        "100% policy_text",
        "Volunteer handbook",
    ]
    await call(w, "POST", f"/{ready['id']}/publish", {"version_id": version})
    assert await titles("status=PUBLISHED") == ["Volunteer handbook"]
    # A published document whose replacement failed also needs attention.
    replaced = await call(
        w,
        "POST",
        f"/{ready['id']}/versions",
        {"content": TEXT + "\nA later change.\n"},
        expected=201,
    )
    failed = await w["db"].get(
        KnowledgeVersion, uuid.UUID(replaced["latest_version"]["id"])
    )
    failed.status, failed.error_code = "FAILED", "NO_TEXT"
    await w["db"].commit()
    assert await titles("status=NEEDS_ATTENTION") == ["Volunteer handbook"]


async def test_counts_equal_the_list(workflow):
    w = workflow
    today = business_today()

    async def check(**expected):
        counts = await call(w, "GET", "/summary")
        assert list(counts) == [
            "NEEDS_ATTENTION",
            "READY_TO_REVIEW",
            "REVIEW_DUE",
            "PUBLISHED",
        ]
        for status, total in counts.items():
            listed = await call(w, "GET", f"?status={status}")
            assert len(listed) == total, status
        assert counts == dict.fromkeys(counts, 0) | expected

    await check()
    due = await call(
        w, "POST", "", body(content=TEXT, review_date=str(today)), expected=201
    )
    later = await call(
        w,
        "POST",
        "",
        body(content=TEXT + "B", review_date=str(today + timedelta(days=1))),
        expected=201,
    )
    # A document that is still being read is not ready, but its review can be due.
    await check(REVIEW_DUE=1)
    version = await mark_ready(w, due)
    await mark_ready(w, later)
    await check(REVIEW_DUE=1, READY_TO_REVIEW=2)
    path = f"/{due['id']}"
    await call(w, "POST", path + "/publish", {"version_id": version})
    await check(REVIEW_DUE=1, READY_TO_REVIEW=1, PUBLISHED=1)

    # A published document also counts for what waits in its newer version.
    newer = await call(
        w, "POST", path + "/versions", {"content": TEXT + "C"}, expected=201
    )
    await check(REVIEW_DUE=1, READY_TO_REVIEW=1, PUBLISHED=1)
    await mark_ready(w, newer)
    await check(REVIEW_DUE=1, READY_TO_REVIEW=2, PUBLISHED=1)
    row = await w["db"].get(KnowledgeVersion, uuid.UUID(newer["latest_version"]["id"]))
    row.status, row.error_code = "FAILED", "NO_TEXT"
    await w["db"].commit()
    await check(NEEDS_ATTENTION=1, REVIEW_DUE=1, READY_TO_REVIEW=1, PUBLISHED=1)

    # Archived and deleted documents need no review.
    await call(w, "POST", path + "/archive")
    await call(w, "DELETE", f"/{later['id']}", expected=204)
    await check()


async def test_only_people_with_the_permission_can_see_or_change_it(workflow):
    w = workflow
    document = await call(w, "POST", "", body(content=TEXT), expected=201)
    path = f"/{document['id']}"
    version = document["latest_version"]["id"]
    for user in ("volunteer", "applicant"):
        for method, target, json in (
            ("GET", "", None),
            ("GET", "/options", None),
            ("GET", "/summary", None),
            ("GET", path, None),
            ("GET", f"{path}/versions/{version}/sections", None),
            ("GET", f"{path}/versions/{version}/text", None),
            (
                "POST",
                f"{path}/versions/{version}/text",
                {"content": TEXT, "expected_version_id": version},
            ),
            ("POST", "", body(content="Text from someone else entirely.")),
            ("PUT", path, body()),
            ("POST", path + "/publish", {"version_id": version}),
            ("POST", path + "/archive", None),
            ("DELETE", path, None),
        ):
            await call(w, method, target, json, user=user, expected=403)


async def test_a_file_of_someone_else_or_another_purpose_is_refused(workflow):
    w = workflow
    context = (w["client"], w["db"], w["storage"], None, None, w["headers"]["admin"])
    result, session = await flows.file_tests.initiate(context)
    flows.file_tests.put(context, result, session)
    assert (await flows.file_tests.complete(context, result)).status_code == 200
    await call(w, "POST", "", body(file_id=result["file_id"]), expected=422)
    await call(w, "POST", "", body(file_id=str(uuid.uuid4())), expected=404)
    assert await w["db"].scalar(select(func.count(KnowledgeDocument.id))) == 0


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"content": TEXT, "file_id": str(uuid.uuid4())},
        {"content": "short"},
        {"content": TEXT, "category": "UNKNOWN"},
        {"content": TEXT, "title": "  "},
    ],
)
async def test_invalid_documents_are_refused_without_echoing_the_text(workflow, change):
    response = await workflow["client"].post(
        "/api/v1/knowledge/documents",
        json=body(**change),
        headers=workflow["headers"]["admin"],
    )
    assert response.status_code == 422
    assert "5th of every month" not in response.text


async def test_a_question_shows_what_vimo_would_find(workflow, monkeypatch):
    async def no_vector(*_args):
        return None

    async def found(_sessions, _settings, _client, question, *, role_ids, vector):
        assert (question, role_ids, vector) == ("When are reports due?", None, None)
        return SearchResult(
            [
                FoundSection(
                    id=uuid.uuid4(),
                    document_id=uuid.uuid4(),
                    version_id=uuid.uuid4(),
                    title="Volunteer handbook",
                    headings=["Reports"],
                    content="Reports are due on the 5th.",
                    page_start=None,
                    page_end=None,
                )
            ],
            by_meaning=False,
        )

    monkeypatch.setattr("app.modules.knowledge.routers.search.search", found)
    monkeypatch.setattr(
        "app.modules.knowledge.routers.search.question_vector", no_vector
    )
    w = workflow
    path = "/api/v1/knowledge/search"
    question = {"question": "  When are reports due?  "}
    response = await w["client"].post(
        path, json=question, headers=w["headers"]["admin"]
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["by_meaning"] is False
    assert data["sections"][0]["title"] == "Volunteer handbook"
    assert response.headers["cache-control"] == "no-store"
    for question in ("", "x" * 501):
        response = await w["client"].post(
            path, json={"question": question}, headers=w["headers"]["admin"]
        )
        assert response.status_code == 422
