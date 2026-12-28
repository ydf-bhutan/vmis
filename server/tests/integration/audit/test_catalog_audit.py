"""Geography, qualification, catalog and badge rule evidence through the worker."""

import uuid

import pytest
from sqlalchemy import select

from app.modules.audit.models import AuditOutbox
from app.modules.locations.models import Country, Location, LocationType
from app.modules.onboarding.models import WorkflowEvent
from app.modules.sdgs.models import Sdg
from app.modules.skills.models import Skill
from app.seeders.seed_bhutan_locations import seed as seed_geography
from app.shared import catalog_audit
from tests.integration.audit.test_onboarding_audit import promoted, staged
from tests.integration.badge_rules.test_badge_rules_integration import upload
from tests.support import onboarding as flows
from tests.support.badges import payload

pytestmark = flows.pytestmark
PRIVATE = "Private wording that must stay out"
GEOGRAPHY = "/admin/locations"


async def remove(w, path, expected=200):
    response = await w["client"].delete("/api/v1" + path, headers=w["headers"]["admin"])
    assert response.status_code == expected, response.text


def summary(logs):
    return [(log.action, log.changes) for log in logs]


@pytest.mark.parametrize(
    "route,entity",
    [
        ("skills", "skill"),
        ("occupations", "occupation"),
        ("event-types", "event_type"),
        ("focus-areas", "focus_area"),
        ("sdgs", "sdg"),
        ("gnh-pillars", "gnh_pillar"),
    ],
)
async def test_catalog_history(workflow, route, entity):
    w = workflow
    body = {"name": "Audit catalog entry", "description": PRIVATE}
    row = await flows.call(w, "POST", f"/{route}", body, expected=201)
    path = f"/{route}/{row['id']}"
    goal_number = await w["db"].scalar(
        select(Sdg.goal_number).where(Sdg.id == uuid.UUID(row["id"]))
    )
    await flows.call(w, "POST", f"/{route}", body, expected=409)
    await flows.call(w, "PUT", path, body)  # Nothing changed.
    renamed = {"name": "Audit catalog record", "description": "Rewritten"}
    for _ in range(2):
        await flows.call(w, "PUT", path, renamed)
    for _ in range(2):
        await flows.call(w, "PATCH", f"{path}/status", {"is_active": False})
    await remove(w, path)

    logs = await promoted(w, entity, row["id"])
    number = {"goal_number": goal_number} if entity == "sdg" else {}
    prefix = entity.upper()
    assert summary(logs) == [
        (
            f"{prefix}_CREATED",
            {"name": "Audit catalog entry", "is_active": True, **number},
        ),
        (
            f"{prefix}_UPDATED",
            {
                "changed_fields": ["description", "name"],
                "before": {"name": "Audit catalog entry"},
                "after": {"name": "Audit catalog record"},
            },
        ),
        (
            f"{prefix}_STATUS_UPDATED",
            {
                "changed_fields": ["is_active"],
                "before": {"is_active": True},
                "after": {"is_active": False},
            },
        ),
        (
            f"{prefix}_DELETED",
            {
                "before": {
                    "name": "Audit catalog record",
                    "is_active": False,
                    **number,
                },
                "after": None,
            },
        ),
    ]
    assert logs[-1].target_snapshot["name"] == "Audit catalog record"
    assert {log.actor_user_id for log in logs} == {w["users"]["admin"]}
    detail = await flows.call(w, "GET", f"/admin/audit-logs/{logs[-1].id}")
    assert detail["target"]["source_unavailable"] is True
    assert PRIVATE not in str(summary(logs))


async def test_catalog_change_rolls_back_without_its_evidence(workflow, monkeypatch):
    w = workflow
    row = await flows.call(w, "POST", "/skills", {"name": "Audit skill"}, expected=201)

    async def unavailable(*_args, **_kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(catalog_audit, "capture", unavailable)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        await w["client"].put(
            f"/api/v1/skills/{row['id']}",
            json={"name": "Unrecorded name"},
            headers=w["headers"]["admin"],
        )
    name = await w["db"].scalar(
        select(Skill.name).where(Skill.id == uuid.UUID(row["id"]))
    )
    assert name == "Audit skill"


async def test_qualification_history_and_blocked_deletion(workflow):
    w = workflow
    path = "/admin/qualifications"
    row = await flows.call(
        w, "POST", path, {"name": "Audit diploma", "description": PRIVATE}, expected=201
    )
    path = f"{path}/{row['id']}"
    for _ in range(2):
        await flows.call(w, "PATCH", path, {"name": "Audit degree"})
    profile = "/me/volunteer-profile"
    await flows.call(
        w, "PATCH", profile, {"qualification_id": row["id"]}, as_user="volunteer"
    )
    await remove(w, path, expected=409)
    await flows.call(
        w, "PATCH", profile, {"qualification_id": None}, as_user="volunteer"
    )
    for _ in range(2):
        await flows.call(w, "PATCH", f"{path}/status", {"is_active": False})
    await remove(w, path)

    logs = await promoted(w, "qualification", row["id"])
    assert summary(logs) == [
        ("CREATED", {"name": "Audit diploma", "is_active": True}),
        (
            "UPDATED",
            {
                "changed_fields": ["name"],
                "before": {"name": "Audit diploma"},
                "after": {"name": "Audit degree"},
            },
        ),
        ("DEACTIVATED", {"before": {"is_active": True}, "after": {"is_active": False}}),
        (
            "DELETED",
            {"before": {"name": "Audit degree", "is_active": False}, "after": None},
        ),
    ]
    assert logs[-1].target_snapshot["name"] == "Audit degree"
    topics = await w["db"].scalars(
        select(WorkflowEvent.topic).where(
            WorkflowEvent.payload["entity_id"].astext == row["id"]
        )
    )
    assert sorted(topics) == [
        "qualification.CREATED",
        "qualification.DEACTIVATED",
        "qualification.DELETED",
        "qualification.UPDATED",
    ]


async def test_badge_rule_history(workflow):
    w = workflow
    body = payload(name="Audit bronze", description=PRIVATE)
    row = await flows.call(w, "POST", "/badge-rules", body, expected=201)
    path = f"/badge-rules/{row['id']}"
    # An equal instant and amount written differently is not a change.
    await flows.call(
        w,
        "PUT",
        path,
        {**body, "threshold_value": "100.00", "effective_at": "2026-10-08T04:00:00Z"},
    )
    changed = {
        **body,
        "name": "Audit silver",
        "description": "Rewritten",
        "threshold_value": "150.5",
        "expires_at": "2027-10-08T04:00:00Z",
    }
    for _ in range(2):
        await flows.call(w, "PUT", path, changed)
    # Artwork is listed by name; its file has its own evidence.
    artwork = str(await upload(w))
    await flows.call(w, "PUT", path, {**changed, "badge_file_id": artwork})
    for _ in range(2):
        await flows.call(w, "PATCH", f"{path}/status", {"is_active": False})
    await remove(w, path)

    logs = await promoted(w, "badge_rule", row["id"])
    assert [log.action for log in logs] == [
        "BADGE_RULE_CREATED",
        "BADGE_RULE_UPDATED",
        "BADGE_RULE_UPDATED",
        "BADGE_RULE_STATUS_UPDATED",
        "BADGE_RULE_DELETED",
    ]
    assert logs[0].changes == {
        "name": "Audit bronze",
        "eligible_user_type": "BOTH",
        "measurement_type": "VERIFIED_VOLUNTEER_HOURS",
        "threshold_value": 100.0,
        "award_method": "AUTOMATIC",
        "award_certificate_when_earned": False,
        "effective_at": "2026-10-08T04:00:00+00:00",
        "expires_at": None,
        "display_order": 0,
        "is_active": True,
    }
    assert logs[1].changes == {
        "changed_fields": ["description", "expires_at", "name", "threshold_value"],
        "before": {
            "expires_at": None,
            "name": "Audit bronze",
            "threshold_value": 100.0,
        },
        "after": {
            "expires_at": "2027-10-08T04:00:00+00:00",
            "name": "Audit silver",
            "threshold_value": 150.5,
        },
    }
    assert logs[2].changes == {"changed_fields": ["artwork"]}
    assert logs[3].changes["after"] == {"is_active": False}
    assert logs[4].changes["before"]["threshold_value"] == 150.5
    assert [log.target_snapshot["name"] for log in logs] == [
        "Audit bronze",
        "Audit silver",
        "Audit silver",
        "Audit silver",
        "Audit silver",
    ]
    assert PRIVATE not in str(summary(logs))


async def geography(w):
    country = await flows.call(
        w, "POST", f"{GEOGRAPHY}/countries", {"name": "Audit country"}, expected=201
    )
    types = [
        await flows.call(
            w,
            "POST",
            f"{GEOGRAPHY}/types",
            {
                "country_id": country["id"],
                "code": code,
                "name": code.title(),
                "category": "OTHER",
                "level_order": level,
            },
            expected=201,
        )
        for code, level in (("REGION", 10), ("DISTRICT", 20))
    ]

    async def area(name, kind, parent=None):
        return await flows.call(
            w,
            "POST",
            GEOGRAPHY,
            {
                "country_id": country["id"],
                "location_type_id": kind["id"],
                "parent_id": parent and parent["id"],
                "name": name,
            },
            expected=201,
        )

    return country, types, area


async def test_location_history_names_parents_and_counts_the_branch(workflow):
    w = workflow
    country, (region, district), area = await geography(w)
    north, south = await area("North", region), await area("South", region)
    child = await area("Valley", district, north)
    path = f"{GEOGRAPHY}/{child['id']}"
    edit = {"name": "Upper valley", "latitude": "27.5"}
    for _ in range(2):
        await flows.call(w, "PATCH", path, edit)
    for _ in range(2):
        await flows.call(w, "POST", f"{path}/move", {"parent_id": south["id"]})
    branch = f"{GEOGRAPHY}/{south['id']}/deactivate"
    await flows.call(w, "POST", branch, expected=409)
    for _ in range(2):
        await flows.call(w, "POST", f"{branch}?cascade=true")
    await remove(w, path)

    logs = await promoted(w, "location", child["id"])
    assert summary(logs)[1:3] == [
        (
            "LOCATION_UPDATED",
            {
                "changed_fields": ["latitude", "name"],
                "before": {"latitude": None, "name": "Valley"},
                "after": {"latitude": 27.5, "name": "Upper valley"},
            },
        ),
        (
            "LOCATION_MOVED",
            {"before": {"parent": "North"}, "after": {"parent": "South"}},
        ),
    ]
    assert logs[0].changes["location_type"] == "District (DISTRICT)"
    assert logs[0].changes["parent"] == "North"
    assert logs[0].target_snapshot["country_name"] == "Audit country"
    deleted = logs[3].changes["before"]
    assert logs[3].action == "LOCATION_DELETED"
    assert deleted["parent"] == "South" and deleted["parent_id"] == south["id"]
    assert deleted["is_active"] is False
    [closed] = [
        log
        for log in await promoted(w, "location", south["id"])
        if log.action == "LOCATION_STATUS_UPDATED"
    ]
    assert closed.changes == {
        "changed_fields": ["is_active"],
        "before": {"is_active": True},
        "after": {"is_active": False},
        "child_locations_deactivated": 1,
    }
    assert country["id"] == closed.target_snapshot["country_id"]


async def test_country_type_and_parent_rule_history(workflow):
    w = workflow
    country, (region, district), _ = await geography(w)
    country_path = f"{GEOGRAPHY}/countries/{country['id']}"
    for _ in range(2):
        await flows.call(w, "PATCH", country_path, {"official_name": "Audit Republic"})
    rule = {"parent_type_id": region["id"], "child_type_id": district["id"]}
    await flows.call(w, "POST", f"{GEOGRAPHY}/parent-rules", rule, expected=201)
    await flows.call(w, "POST", f"{GEOGRAPHY}/parent-rules", rule, expected=409)
    type_path = f"{GEOGRAPHY}/types/{district['id']}"
    await remove(w, type_path, expected=409)
    await remove(w, f"{GEOGRAPHY}/parent-rules/{region['id']}/{district['id']}")
    for _ in range(2):
        await flows.call(w, "PATCH", type_path, {"level_order": 30})
        await flows.call(w, "POST", f"{type_path}/deactivate")
    await remove(w, type_path)
    await remove(w, f"{GEOGRAPHY}/types/{region['id']}")
    for _ in range(2):
        await flows.call(w, "POST", f"{country_path}/deactivate")
    await remove(w, country_path)

    logs = await promoted(w, "location_type", district["id"])
    pair = {"parent_type": "Region", "child_type": "District"}
    assert [log.action for log in logs] == [
        "LOCATION_TYPE_CREATED",
        "LOCATION_PARENT_RULE_CREATED",
        "LOCATION_PARENT_RULE_DELETED",
        "LOCATION_TYPE_UPDATED",
        "LOCATION_TYPE_STATUS_UPDATED",
        "LOCATION_TYPE_DELETED",
    ]
    assert logs[1].changes == logs[2].changes == pair
    assert logs[3].changes["before"] == {"level_order": 20}
    assert all(log.target_snapshot["country_name"] == "Audit country" for log in logs)
    logs = await promoted(w, "country", country["id"])
    assert [log.action for log in logs] == [
        "COUNTRY_CREATED",
        "COUNTRY_UPDATED",
        "COUNTRY_STATUS_UPDATED",
        "COUNTRY_DELETED",
    ]
    assert logs[1].changes["after"] == {"official_name": "Audit Republic"}
    assert logs[3].target_snapshot["name"] == "Audit country"


async def test_geography_seed_is_attributed_to_the_system(workflow):
    w = workflow
    await seed_geography(w["db"])
    imports = await staged(w, "geography_import", uuid.UUID(int=1))
    await seed_geography(w["db"])
    # A run that changes nothing adds no event.
    assert await staged(w, "geography_import", uuid.UUID(int=1)) == imports

    bhutan = await w["db"].scalar(select(Country).where(Country.is_bhutan))
    gewog = await w["db"].scalar(
        select(Location)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .where(LocationType.country_id == bhutan.id, LocationType.code == "GEWOG")
        .limit(1)
    )
    village = LocationType(
        country_id=bhutan.id,
        code="VILLAGE",
        name="Village",
        category="LOCALITY",
        level_order=40,
    )
    w["db"].add(village)
    await w["db"].flush()
    obsolete = Location(
        country_id=bhutan.id,
        location_type_id=village.id,
        parent_id=gewog.id,
        name="Legacy village",
    )
    w["db"].add(obsolete)
    await w["db"].commit()
    ids = (obsolete.id, village.id)
    await seed_geography(w["db"])

    events = [
        *(await staged(w, "location", ids[0])),
        *(await staged(w, "location_type", ids[1])),
        (await staged(w, "geography_import", uuid.UUID(int=1)))[-1],
    ]
    assert [event["action"] for event in events] == [
        "LOCATION_DELETED",
        "LOCATION_TYPE_DELETED",
        "REFERENCE_GEOGRAPHY_SEEDED",
    ]
    assert [event["reason_code"] for event in events] == [
        "BHUTAN_HIERARCHY_NORMALIZED",
        "BHUTAN_HIERARCHY_NORMALIZED",
        None,
    ]
    assert all(
        event["actor_type"] == "system"
        and event["actor_snapshot"]["name"] == "Geography seed"
        for event in events
    )
    assert events[0]["target_snapshot"]["name"] == "Legacy village"
    assert events[2]["changes"] == {"locations_deleted": 1, "types_deleted": 1}
    assert events[2]["target_snapshot"]["name"] == "Reference geography"


async def test_denied_catalog_change_adds_no_event(workflow):
    w = workflow
    name = f"Denied {uuid.uuid4().hex}"
    for path in ("/skills", "/sdgs", f"{GEOGRAPHY}/countries"):
        await flows.call(
            w, "POST", path, {"name": name}, as_user="volunteer", expected=403
        )
    assert not list(
        await w["db"].scalars(
            select(AuditOutbox.id).where(
                AuditOutbox.payload["target_snapshot"]["name"].astext == name
            )
        )
    )
