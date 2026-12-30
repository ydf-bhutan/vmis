"""Records of another area, or of another person, stay closed in every module."""

import pytest

from app.main import app
from app.modules.permissions.catalog import GROUP_OPERATIONS
from tests.integration.roles.test_permission_access import (
    POLICY,
    access,  # noqa: F401
    label,
)
from tests.support.two_areas import (
    build_area,
    record_paths,
    request_arguments,
    revealed,
)

pytestmark = pytest.mark.asyncio

ROWS = [
    row
    for row in POLICY
    if row["policy"] not in {"public-auth-or-reference", "bearer-stream"}
]
PUBLISHED = {"event_open", "event_done"}
# What anyone signed in may do with a published event, or with their own bookmarks.
OPEN_TO_ALL = {
    "GET /events/{event_id}/volunteer-view": PUBLISHED,
    "POST /events/{event_id}/saved": {"event_open"},
    "DELETE /events/{event_id}/saved": {
        "event_draft",
        "event_pending",
        "event_open",
        "event_members",
        "event_done",
    },
}
# Refused with the reason, because the event is public: it has already ended.
EVENT_ENDED = {
    "POST /events/{event_id}/registrations": {"event_done"},
    "POST /events/{event_id}/registrations/waitlist": {"event_done"},
}
PUBLIC_TEXT = {"event open", "event done", "event details", "venue", "organization"}
# Records each person opens in their own area. Without these, a refusal in the other
# area would prove nothing.
COORDINATOR_OPENS = {
    "event_done",
    "event_open",
    "org",
    "portfolio",
    "volunteer",
}
OPENS = {
    "cluster": COORDINATOR_OPENS
    | {"event_draft", "event_file", "event_members", "event_pending", "membership"}
    | {"consent", "shortlist"},
    "dzongkhag_coordinator": COORDINATOR_OPENS | {"applicant", "consolidated"},
    "volunteer": {
        "active_membership",
        "announcement",
        "conversation",
        "event_members",
        "feedback",
        "portfolio",
        "private_file",
        "testimonial",
    },
    "applicant": {"application", "org_request"},
}


@pytest.mark.parametrize("person", OPENS)
async def test_records_of_another_area_are_refused(access, person):  # noqa: F811
    inside = await build_area(access, "INSIDE", 0)
    outside = await build_area(access, "OUTSIDE", 1)
    spec = app.openapi()
    problems, opened = [], set()
    async with access.signed_in(getattr(inside, person)) as request:

        async def call(row, path, area):
            arguments = request_arguments(spec, row["method"], row["path"], area)
            return await request(row["method"], path, **arguments)

        for row in ROWS:
            name = label(row)
            if "{" not in row["path"]:
                if row["method"] == "GET":
                    response = await call(row, row["path"], inside)
                    found = revealed(response, outside)
                    if name == "GET /events/opportunities":
                        found -= PUBLIC_TEXT
                    if found:
                        problems.append((name, "list", sorted(found)))
                continue
            if row["method"] == "GET":
                for record, path in record_paths(row["path"], inside):
                    if (await call(row, path, inside)).status_code == 200:
                        opened.add(record)
            for record, path in record_paths(row["path"], outside):
                response = await call(row, path, outside)
                found = revealed(response, outside)
                if record in OPEN_TO_ALL.get(name, set()):
                    if response.status_code != 200 or found - PUBLIC_TEXT:
                        problems.append((name, record, sorted(found)))
                elif record in EVENT_ENDED.get(name, set()):
                    if response.status_code not in {403, 409} or found:
                        problems.append((name, record, response.text[:160]))
                elif response.status_code not in {403, 404} or found:
                    problems.append((name, record, response.text[:160]))
    assert problems == []
    assert OPENS[person] - opened == set()


PEOPLE = {
    "applicant",
    "cluster coordinator",
    "dzongkhag coordinator",
    "volunteer",
}
EVENT_TEXT = {"event details", "organization", "venue"}
PUBLISHED_EVENTS = EVENT_TEXT | {"event open", "event done"}
# Every record of an unrelated area that each permission shows on its own. A
# permission missing here shows none, including those limited to an assignment.
SHOWS = {
    "personal.use": PUBLISHED_EVENTS,
    "events.take_part": PUBLISHED_EVENTS,
    "accounts.view": PEOPLE,
    "accounts.administer": PEOPLE,
    "accounts.remove": PEOPLE,
    "organizations.view": {"organization"},
    "organizations.manage_all": {"organization", "applicant", "membership message"},
    "organizations.requests_all": {
        "organization",
        "applicant",
        "requested organization",
    },
    "volunteers.view_all": {"organization", "volunteer"},
    "volunteers.applications_review": {"applicant"},
    "consent.manage_all": {
        "organization",
        "applicant",
        "guardian",
        "consent_document",
    },
    "portfolio.review_all": {"volunteer", "skill", "portfolio_evidence"},
    "coordinators.assignments_view": {
        "organization",
        "cluster coordinator",
        "dzongkhag coordinator",
    },
    "coordinators.administer": {
        "organization",
        "applicant",
        "application reason",
        "cluster coordinator",
        "coordinator_supporting_document",
        "dzongkhag coordinator",
    },
    "events.approvals": EVENT_TEXT | {"event pending"},
    "events.all_areas": PUBLISHED_EVENTS
    | {
        "cluster coordinator",
        "event feedback",
        "event members only",
        "event pending",
        "report challenges",
        "report summary",
        "volunteer",
    },
    "certificates.approvals": {
        "certificate rationale",
        "cluster coordinator",
        "event done",
    },
    "announcements.administer": {
        "announcement",
        "announcement details",
        "draft announcement",
        "draft details",
        "organization",
    },
    "testimonials.moderate": {"experience", "lessons", "testimonial", "volunteer"},
    "feedback.administer": {"volunteer"},
    "files.admin": {"event_attachment", "general_private_document"},
}
CODES = sorted(GROUP_OPERATIONS)


@pytest.mark.parametrize("part", range(4))
async def test_each_permission_shows_only_its_own_records(access, part):  # noqa: F811
    area = await build_area(access, "OUTSIDE", 1)
    spec = app.openapi()
    shown = {}
    for code in CODES[part::4]:
        operations = GROUP_OPERATIONS[code]
        found = set()
        async with access.signed_in(await access.user(code)) as request:
            for row in ROWS:
                if (
                    row["method"] != "GET"
                    or not operations.issuperset(row["all"])
                    or not all(operations.intersection(items) for items in row["any"])
                ):
                    continue
                paths = (
                    [path for _, path in record_paths(row["path"], area)]
                    if "{" in row["path"]
                    else [row["path"]]
                )
                arguments = request_arguments(spec, "GET", row["path"], area)
                for path in paths:
                    response = await request("GET", path, **arguments)
                    found |= revealed(response, area)
        shown[code] = found
    assert shown == {code: SHOWS.get(code, set()) for code in shown}
