"""Testimonials HTTP/auth/persistence tests against a migrated disposable database."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import func, select

from app.core.config import get_settings
from app.modules.auth.services.security import create_access_token
from app.modules.onboarding.services.common import now
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.testimonials.models import Testimonial as StoryRecord
from app.modules.users.models import UserStatus
from app.modules.users.models.user_profile import UserProfile
from tests.support.factories import make_user

OWN = "/api/v1/testimonials"
ADMIN = "/api/v1/admin/testimonials"
PUBLIC = "/api/v1/public/testimonials"
PAYLOAD = {
    "title": " Working together ",
    "related_activity": " Community cleanup ",
    "experience_description": " I helped my community. ",
    "lessons_learned": " Teamwork matters. ",
}


@pytest_asyncio.fixture
async def actors(db_session):
    async def user_with_rights(label, role_code, rights):
        role = await db_session.scalar(select(Role).where(Role.code == role_code))
        if role is None:
            role = Role(code=role_code, name=f"Testimonial {label}")
            db_session.add(role)
            await db_session.flush()
        group_codes = set()
        if rights:
            group_codes.add(
                "testimonials.moderate"
                if "read_all" in rights
                else "testimonials.submit"
            )
        for code in group_codes:
            permission = await db_session.scalar(
                select(Permission).where(Permission.code == code)
            )
            assert permission is not None, f"Seed the permission group {code}"
            if await db_session.get(RolePermission, (role.id, permission.id)) is None:
                db_session.add(
                    RolePermission(role_id=role.id, permission_id=permission.id)
                )
        user = make_user(
            email=f"{label}@example.test",
            username=label,
            volunteer_enrolled_at=now() if role_code == "USER" else None,
        )
        db_session.add(user)
        await db_session.flush()
        db_session.add_all(
            [
                UserRole(user_id=user.id, role_id=role.id),
                UserProfile(
                    user_id=user.id, first_name=label.capitalize(), last_name="Tester"
                ),
            ]
        )
        await db_session.commit()
        token = create_access_token(user.id, get_settings())
        return SimpleNamespace(user=user, headers={"Authorization": f"Bearer {token}"})

    return SimpleNamespace(
        owner=await user_with_rights(
            "owner",
            "USER",
            ["create_own", "read_own", "withdraw_own", "delete_own"],
        ),
        other=await user_with_rights(
            "other",
            "CLUSTER_COORDINATOR",
            ["create_own", "read_own", "withdraw_own", "delete_own"],
        ),
        dzongkhag=await user_with_rights(
            "dzongkhag",
            "DZONGKHAG_COORDINATOR",
            ["create_own", "read_own", "withdraw_own", "delete_own"],
        ),
        admin=await user_with_rights(
            "reviewer",
            "TESTIMONIAL_REVIEWER",
            ["read_all", "publish", "reject", "unpublish"],
        ),
        viewer=await user_with_rights("viewer", "TESTIMONIAL_VIEWER", []),
        outsider=await user_with_rights("outsider", "TESTIMONIAL_OUTSIDER", []),
        ineligible=await user_with_rights(
            "ineligible", "TESTIMONIAL_INELIGIBLE", ["create_own"]
        ),
    )


async def submit(client, actor, **overrides):
    response = await client.post(
        OWN, json={**PAYLOAD, **overrides}, headers=actor.headers
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


@pytest.mark.asyncio
async def test_submit_review_publish_unpublish_and_republish(api_client, actors):
    row = await submit(api_client, actors.owner)
    identifier = row["id"]
    assert row["title"] == "Working together"
    assert row["related_activity"] == "Community cleanup"
    assert row["experience_description"] == "I helped my community."
    assert row["status"] == "PENDING"
    assert [event["to_status"] for event in row["status_events"]] == ["PENDING"]
    assert (await api_client.get(PUBLIC)).json()["data"] == []

    own = await api_client.get(OWN, headers=actors.owner.headers)
    assert [item["id"] for item in own.json()["data"]] == [identifier]
    assert (await api_client.get(OWN, headers=actors.other.headers)).json()[
        "data"
    ] == []
    assert (
        await api_client.get(f"{OWN}/{identifier}", headers=actors.other.headers)
    ).status_code == 404
    review = await api_client.get(ADMIN, headers=actors.admin.headers)
    assert review.json()["data"][0]["id"] == identifier

    published = await api_client.post(
        f"{ADMIN}/{identifier}/publish", headers=actors.admin.headers
    )
    assert published.status_code == 200, published.text
    first_published = published.json()["data"]["published_at"]
    assert published.json()["data"]["status_changed_by_user_id"] == str(
        actors.admin.user.id
    )
    public = await api_client.get(PUBLIC)
    assert public.headers["cache-control"] == "no-store"
    assert public.json()["data"] == [
        {
            "id": identifier,
            "quote": "I helped my community.",
            "name": "Owner Tester",
            "role": "Volunteer",
        }
    ]
    # The anonymous contract must never grow private fields by inheriting the admin schema.
    assert set(public.json()["data"][0]) == {"id", "quote", "name", "role"}
    assert (
        await api_client.post(
            f"{ADMIN}/{identifier}/publish", headers=actors.admin.headers
        )
    ).status_code == 409
    assert (
        await api_client.post(
            f"{ADMIN}/{identifier}/reject", headers=actors.admin.headers
        )
    ).status_code == 409
    assert (
        await api_client.post(
            f"{ADMIN}/{identifier}/unpublish", headers=actors.admin.headers
        )
    ).status_code == 200
    assert (await api_client.get(PUBLIC)).json()["data"] == []
    assert (
        await api_client.post(
            f"{ADMIN}/{identifier}/reject", headers=actors.admin.headers
        )
    ).status_code == 200
    assert (await api_client.get(PUBLIC)).json()["data"] == []
    again = await api_client.post(
        f"{ADMIN}/{identifier}/publish", headers=actors.admin.headers
    )
    assert again.status_code == 200
    assert again.json()["data"]["published_at"] == first_published
    assert [event["to_status"] for event in again.json()["data"]["status_events"]] == [
        "PENDING",
        "PUBLISHED",
        "UNPUBLISHED",
        "REJECTED",
        "PUBLISHED",
    ]
    assert (
        await api_client.get(f"{OWN}/{identifier}", headers=actors.owner.headers)
    ).json()["data"]["status"] == "PUBLISHED"


@pytest.mark.asyncio
async def test_authorization_and_invalid_transition_leave_history_unchanged(
    api_client, actors
):
    row = await submit(api_client, actors.owner)
    path = f"{ADMIN}/{row['id']}"
    assert (await api_client.get(OWN)).status_code == 401
    assert (await api_client.get(ADMIN)).status_code == 401
    assert (
        await api_client.get(ADMIN, headers=actors.owner.headers)
    ).status_code == 403
    assert (
        await api_client.post(OWN, json=PAYLOAD, headers=actors.outsider.headers)
    ).status_code == 403
    assert (
        await api_client.post(OWN, json=PAYLOAD, headers=actors.ineligible.headers)
    ).status_code == 403
    for actor in (actors.owner, actors.other, actors.viewer, actors.outsider):
        for action in ("publish", "reject", "unpublish"):
            assert (
                await api_client.post(f"{path}/{action}", headers=actor.headers)
            ).status_code == 403
    assert (
        await api_client.post(f"{path}/unpublish", headers=actors.admin.headers)
    ).status_code == 409
    detail = (await api_client.get(path, headers=actors.admin.headers)).json()["data"]
    assert detail["status"] == "PENDING"
    assert len(detail["status_events"]) == 1
    assert detail["status_changed_at"] is None
    assert (
        await api_client.get(f"{ADMIN}/{uuid.uuid4()}", headers=actors.admin.headers)
    ).status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "initial", ["PENDING", "PUBLISHED", "REJECTED", "UNPUBLISHED", "WITHDRAWN"]
)
async def test_owner_delete_removes_private_and_public_visibility_but_retains_admin_history(
    api_client, actors, db_session, initial
):
    from app.modules.onboarding.models import AuditLog

    row = await submit(api_client, actors.owner)
    path = f"{ADMIN}/{row['id']}"
    if initial in {"PUBLISHED", "UNPUBLISHED"}:
        assert (
            await api_client.post(f"{path}/publish", headers=actors.admin.headers)
        ).status_code == 200
    if initial == "UNPUBLISHED":
        assert (
            await api_client.post(f"{path}/unpublish", headers=actors.admin.headers)
        ).status_code == 200
    if initial == "REJECTED":
        assert (
            await api_client.post(f"{path}/reject", headers=actors.admin.headers)
        ).status_code == 200
    if initial == "WITHDRAWN":
        assert (
            await api_client.post(
                f"{OWN}/{row['id']}/withdraw", headers=actors.owner.headers
            )
        ).status_code == 200
    before = (await api_client.get(path, headers=actors.admin.headers)).json()["data"]
    assert before["deleted_at"] is None
    response = await api_client.delete(
        f"{OWN}/{row['id']}", headers=actors.owner.headers
    )
    assert response.status_code == 204, response.text
    assert response.content == b""
    assert response.headers["cache-control"] == "no-store"
    assert (await api_client.get(OWN, headers=actors.owner.headers)).json()[
        "data"
    ] == []
    assert (
        await api_client.get(
            OWN, params={"status": initial}, headers=actors.owner.headers
        )
    ).json()["meta"]["total_items"] == 0
    assert (
        await api_client.get(f"{OWN}/{row['id']}", headers=actors.owner.headers)
    ).status_code == 404
    assert (await api_client.get(PUBLIC)).json()["data"] == []
    assert (
        await api_client.post(
            f"{OWN}/{row['id']}/withdraw", headers=actors.owner.headers
        )
    ).status_code == 404
    retained = (await api_client.get(path, headers=actors.admin.headers)).json()["data"]
    assert retained["deleted_at"] is not None
    assert retained["status"] == initial
    assert retained["status_events"] == before["status_events"]
    assert retained["experience_description"] == before["experience_description"]
    assert retained["lessons_learned"] == before["lessons_learned"]
    assert [
        item["id"]
        for item in (await api_client.get(ADMIN, headers=actors.admin.headers)).json()[
            "data"
        ]
    ] == [row["id"]]
    for action in ("publish", "reject", "unpublish"):
        assert (
            await api_client.post(f"{path}/{action}", headers=actors.admin.headers)
        ).status_code == 409
    assert (
        await api_client.delete(f"{OWN}/{row['id']}", headers=actors.owner.headers)
    ).status_code == 204
    after = (await api_client.get(path, headers=actors.admin.headers)).json()["data"]
    assert after["deleted_at"] == retained["deleted_at"]
    identifier = uuid.UUID(row["id"])
    audits = await db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.entity_id == identifier, AuditLog.action == "testimonial_deleted"
        )
    )
    assert audits == 1
    stored = await db_session.get(StoryRecord, identifier)
    assert stored.deleted_by_user_id == actors.owner.user.id


@pytest.mark.asyncio
async def test_owner_delete_enforces_auth_permission_and_ownership(api_client, actors):
    row = await submit(api_client, actors.owner)
    path = f"{OWN}/{row['id']}"
    assert (await api_client.delete(path)).status_code == 401
    assert (
        await api_client.delete(path, headers=actors.admin.headers)
    ).status_code == 404
    for actor in (actors.viewer, actors.outsider):
        assert (await api_client.delete(path, headers=actor.headers)).status_code == 403
    for actor in (actors.other, actors.dzongkhag):
        assert (await api_client.delete(path, headers=actor.headers)).status_code == 404
        own = await submit(api_client, actor)
        assert (
            await api_client.delete(f"{OWN}/{own['id']}", headers=actor.headers)
        ).status_code == 204
    assert (
        await api_client.delete(f"{OWN}/{uuid.uuid4()}", headers=actors.owner.headers)
    ).status_code == 404
    assert (await api_client.get(path, headers=actors.owner.headers)).json()["data"][
        "deleted_at"
    ] is None


@pytest.mark.asyncio
async def test_owner_delete_rolls_back_when_audit_cannot_be_written(
    api_client, actors, monkeypatch
):
    from app.modules.onboarding.models import AuditLog
    from app.modules.testimonials.services import testimonials as service

    row = await submit(api_client, actors.owner)

    def invalid_audit(**values):
        return AuditLog(**{**values, "actor_user_id": uuid.uuid4()})

    monkeypatch.setattr(service, "AuditLog", invalid_audit)
    response = await api_client.delete(
        f"{OWN}/{row['id']}", headers=actors.owner.headers
    )
    assert response.status_code == 409
    after = (
        await api_client.get(f"{OWN}/{row['id']}", headers=actors.owner.headers)
    ).json()["data"]
    assert after["deleted_at"] is None
    assert after["status"] == "PENDING"
    assert after["status_changed_at"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("title", " "),
        ("title", "x" * 201),
        ("experience_description", "\n\t"),
        ("experience_description", "x" * 10001),
        ("lessons_learned", " "),
        ("lessons_learned", "x" * 10001),
        ("related_activity", "x" * 201),
        ("status", "PUBLISHED"),
        ("submitter_user_id", str(uuid.uuid4())),
    ],
)
async def test_invalid_or_forged_submission_is_not_persisted(
    api_client, actors, field, value
):
    response = await api_client.post(
        OWN, json={**PAYLOAD, field: value}, headers=actors.owner.headers
    )
    assert response.status_code == 422
    assert (await api_client.get(OWN, headers=actors.owner.headers)).json()["meta"][
        "total_items"
    ] == 0


@pytest.mark.asyncio
async def test_search_status_role_date_filters_and_pagination(
    api_client, actors, db_session
):
    first = await submit(
        api_client, actors.owner, title="Cleanup 100%_done", related_activity=" "
    )
    second = await submit(api_client, actors.other, title="Another activity")
    assert first["related_activity"] is None
    start = datetime(2026, 11, 4, 18, tzinfo=UTC)
    record = await db_session.get(StoryRecord, uuid.UUID(first["id"]))
    record.created_at = start
    record2 = await db_session.get(StoryRecord, uuid.UUID(second["id"]))
    record2.created_at = start + timedelta(days=1)
    await db_session.commit()
    for filters in (
        {"search": "%_"},
        {"search": "Owner Tester"},
        {"user_type": "VOLUNTEER"},
        {
            "submitted_from": "2026-11-05T00:00:00+06:00",
            "submitted_to": "2026-11-05T23:59:59.999999+06:00",
        },
    ):
        response = await api_client.get(
            ADMIN, params=filters, headers=actors.admin.headers
        )
        assert response.status_code == 200, response.text
        assert [item["id"] for item in response.json()["data"]] == [first["id"]]
    await api_client.post(f"{ADMIN}/{first['id']}/reject", headers=actors.admin.headers)
    filtered = await api_client.get(
        ADMIN, params={"status": "REJECTED"}, headers=actors.admin.headers
    )
    assert [item["id"] for item in filtered.json()["data"]] == [first["id"]]
    for page, identifier in ((1, first["id"]), (2, second["id"])):
        response = await api_client.get(
            ADMIN,
            params={"sort_order": "asc", "page": page, "page_size": 1},
            headers=actors.admin.headers,
        )
        assert [item["id"] for item in response.json()["data"]] == [identifier]
        assert response.json()["meta"]["total_items"] == 2
    for filters in (
        {
            "submitted_from": "2026-11-06T00:00:00Z",
            "submitted_to": "2026-11-05T00:00:00Z",
        },
        {"sort_order": "bad"},
        {"status": "bad"},
        {"page_size": 101},
        {"submitted_from": "2026-11-05T00:00:00"},
    ):
        assert (
            await api_client.get(ADMIN, params=filters, headers=actors.admin.headers)
        ).status_code == 422


@pytest.mark.asyncio
async def test_public_excludes_inactive_authors_and_has_bounded_paging(
    api_client, actors, db_session
):
    rows = [await submit(api_client, actor) for actor in (actors.owner, actors.other)]
    for row in rows:
        await api_client.post(
            f"{ADMIN}/{row['id']}/publish", headers=actors.admin.headers
        )
    response = await api_client.get(PUBLIC, params={"page_size": 1})
    assert len(response.json()["data"]) == 1
    assert response.json()["meta"]["total_items"] == 2
    actors.other.user.status = UserStatus.SUSPENDED
    await db_session.commit()
    assert (await api_client.get(PUBLIC)).json()["meta"]["total_items"] == 1
    actors.owner.user.status = UserStatus.DEACTIVATED
    actors.owner.user.deleted_at = datetime.now(UTC)
    actors.owner.user.deleted_by_user_id = actors.admin.user.id
    actors.owner.user.deletion_reason = "Synthetic test deletion"
    await db_session.commit()
    assert (await api_client.get(PUBLIC)).json()["data"] == []
    assert (await api_client.get(PUBLIC, params={"page_size": 101})).status_code == 422


@pytest.mark.asyncio
async def test_activity_filter_is_literal_case_insensitive_and_owner_scoped(
    api_client, actors
):
    first = await submit(
        api_client,
        actors.owner,
        title="Service",
        related_activity=r"Cleanup 100%_done \ team",
    )
    await submit(
        api_client,
        actors.owner,
        title=r"Cleanup 100%_done \ team",
        related_activity=None,
    )
    await submit(
        api_client, actors.owner, related_activity="Cleanup 100percentXdone other team"
    )
    other = await submit(
        api_client, actors.other, related_activity=r"Cleanup 100%_done \ team"
    )
    for path, actor, expected in (
        (OWN, actors.owner, {first["id"]}),
        (OWN, actors.other, {other["id"]}),
        (ADMIN, actors.admin, {first["id"], other["id"]}),
    ):
        for value in ("  cleanup 100%_done  ", "%_", "\\"):
            response = await api_client.get(
                path,
                params={"related_activity": value, "status": "PENDING"},
                headers=actor.headers,
            )
            assert response.status_code == 200, response.text
            assert {item["id"] for item in response.json()["data"]} == expected
            assert response.json()["meta"]["total_items"] == len(expected)
        invalid = await api_client.get(
            path, params={"related_activity": "x" * 201}, headers=actor.headers
        )
        assert invalid.status_code == 422
    empty = await api_client.get(
        OWN,
        params={"related_activity": "no such activity"},
        headers=actors.owner.headers,
    )
    assert empty.json()["data"] == []
    blank = await api_client.get(
        OWN, params={"related_activity": " "}, headers=actors.owner.headers
    )
    assert blank.json()["meta"]["total_items"] == 3
    combined = await api_client.get(
        ADMIN,
        params={
            "related_activity": "%_",
            "user_type": "VOLUNTEER",
            "search": "Service",
        },
        headers=actors.admin.headers,
    )
    assert [item["id"] for item in combined.json()["data"]] == [first["id"]]


@pytest.mark.asyncio
async def test_republishing_an_older_story_returns_it_to_the_landing_page(
    api_client, actors
):
    oldest = await submit(api_client, actors.owner, title="First published story")
    path = f"{ADMIN}/{oldest['id']}"
    first_publish = await api_client.post(
        f"{path}/publish", headers=actors.admin.headers
    )
    assert first_publish.status_code == 200
    original_publication = first_publish.json()["data"]["published_at"]
    for index in range(10):
        newer = await submit(api_client, actors.owner, title=f"Newer story {index}")
        response = await api_client.post(
            f"{ADMIN}/{newer['id']}/publish", headers=actors.admin.headers
        )
        assert response.status_code == 200
    initial = await api_client.get(PUBLIC, params={"page_size": 10})
    assert initial.json()["meta"]["total_items"] == 11
    assert oldest["id"] not in {item["id"] for item in initial.json()["data"]}
    assert (
        await api_client.post(f"{path}/unpublish", headers=actors.admin.headers)
    ).status_code == 200
    republished = await api_client.post(f"{path}/publish", headers=actors.admin.headers)
    assert republished.status_code == 200
    assert republished.json()["data"]["published_at"] == original_publication
    landing = await api_client.get(PUBLIC, params={"page_size": 10})
    assert landing.json()["data"][0]["id"] == oldest["id"]
    assert len(landing.json()["data"]) == 10


@pytest.mark.asyncio
@pytest.mark.parametrize("initial", ["PENDING", "PUBLISHED", "REJECTED", "UNPUBLISHED"])
async def test_owner_can_withdraw_any_state_and_admin_cannot_republish(
    api_client, actors, initial
):
    row = await submit(api_client, actors.owner)
    identifier = row["id"]
    admin_path = f"{ADMIN}/{identifier}"
    if initial in {"PUBLISHED", "UNPUBLISHED"}:
        response = await api_client.post(
            f"{admin_path}/publish", headers=actors.admin.headers
        )
        assert response.status_code == 200
    if initial == "UNPUBLISHED":
        response = await api_client.post(
            f"{admin_path}/unpublish", headers=actors.admin.headers
        )
        assert response.status_code == 200
    if initial == "REJECTED":
        response = await api_client.post(
            f"{admin_path}/reject", headers=actors.admin.headers
        )
        assert response.status_code == 200
    before = (await api_client.get(admin_path, headers=actors.admin.headers)).json()[
        "data"
    ]

    response = await api_client.post(
        f"{OWN}/{identifier}/withdraw", headers=actors.owner.headers
    )
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    withdrawn = response.json()["data"]
    assert withdrawn["status"] == "WITHDRAWN"
    assert withdrawn["published_at"] == before["published_at"]
    assert withdrawn["status_changed_by_user_id"] == str(actors.owner.user.id)
    assert withdrawn["status_changed_at"] is not None
    assert withdrawn["experience_description"] == before["experience_description"]
    assert withdrawn["status_events"][:-1] == before["status_events"]
    assert withdrawn["status_events"][-1]["from_status"] == initial
    assert withdrawn["status_events"][-1]["to_status"] == "WITHDRAWN"
    assert withdrawn["status_events"][-1]["actor_user_id"] == str(actors.owner.user.id)
    assert (await api_client.get(PUBLIC)).json()["data"] == []
    for path, actor in ((OWN, actors.owner), (ADMIN, actors.admin)):
        listing = await api_client.get(
            path, params={"status": "WITHDRAWN"}, headers=actor.headers
        )
        assert [item["id"] for item in listing.json()["data"]] == [identifier]
    for action in ("publish", "reject", "unpublish"):
        denied = await api_client.post(
            f"{admin_path}/{action}", headers=actors.admin.headers
        )
        assert denied.status_code == 409
    repeated = await api_client.post(
        f"{OWN}/{identifier}/withdraw", headers=actors.owner.headers
    )
    assert repeated.status_code == 409
    after = (await api_client.get(admin_path, headers=actors.admin.headers)).json()[
        "data"
    ]
    assert after["status_events"] == withdrawn["status_events"]
    assert after["status_changed_at"] == withdrawn["status_changed_at"]


@pytest.mark.asyncio
async def test_withdrawal_enforces_auth_permission_and_current_ownership(
    api_client, actors
):
    row = await submit(api_client, actors.owner)
    path = f"{OWN}/{row['id']}/withdraw"
    assert (await api_client.post(path)).status_code == 401
    assert (
        await api_client.post(path, headers=actors.admin.headers)
    ).status_code == 404
    for actor in (actors.viewer, actors.outsider):
        assert (await api_client.post(path, headers=actor.headers)).status_code == 403
    for actor in (actors.other, actors.dzongkhag):
        assert (await api_client.post(path, headers=actor.headers)).status_code == 404
        own = await submit(api_client, actor)
        response = await api_client.post(
            f"{OWN}/{own['id']}/withdraw", headers=actor.headers
        )
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "WITHDRAWN"
    assert (
        await api_client.post(
            f"{OWN}/{uuid.uuid4()}/withdraw", headers=actors.owner.headers
        )
    ).status_code == 404
    unchanged = (
        await api_client.get(f"{OWN}/{row['id']}", headers=actors.owner.headers)
    ).json()["data"]
    assert unchanged["status"] == "PENDING"
    assert len(unchanged["status_events"]) == 1


@pytest.mark.asyncio
async def test_withdrawal_rolls_back_if_history_cannot_be_saved(
    api_client, actors, db_session, monkeypatch
):
    from app.modules.testimonials.models import TestimonialStatusEvent as StatusEvent
    from app.modules.testimonials.services import testimonials as service

    row = await submit(api_client, actors.owner)

    def invalid_history(**values):
        return StatusEvent(**{**values, "actor_user_id": uuid.uuid4()})

    monkeypatch.setattr(service, "TestimonialStatusEvent", invalid_history)
    response = await api_client.post(
        f"{OWN}/{row['id']}/withdraw", headers=actors.owner.headers
    )
    assert response.status_code == 409
    detail = (
        await api_client.get(f"{OWN}/{row['id']}", headers=actors.owner.headers)
    ).json()["data"]
    assert detail["status"] == "PENDING"
    assert detail["status_changed_at"] is None
    assert len(detail["status_events"]) == 1
