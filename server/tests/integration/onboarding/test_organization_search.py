"""Public picker pages are bounded, filtered, deterministic and literal-search safe."""

import uuid

from app.modules.organizations.models import Organization, OrganizationType
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_public_organization_search_pages_and_metadata(workflow):
    w = workflow
    for index in range(45):
        w["db"].add(
            Organization(
                name=f"Pagination School {index:02}",
                organization_type_id=uuid.UUID(w["type"]),
            )
        )
    inactive = OrganizationType(
        name="Hidden picker type", code="HIDDEN_PICKER", is_active=False
    )
    w["db"].add(inactive)
    await w["db"].flush()
    w["db"].add_all(
        [
            Organization(
                name="Pagination School archived",
                organization_type_id=uuid.UUID(w["type"]),
                status="ARCHIVED",
            ),
            Organization(
                name="Pagination School inactive type", organization_type_id=inactive.id
            ),
        ]
    )
    await w["db"].flush()
    ids = []
    for page, count in ((1, 20), (2, 20), (3, 5), (4, 0)):
        response = await w["client"].get(
            "/api/v1/organizations",
            params={"search": "  pagination SCHOOL  ", "page": page, "page_size": 20},
        )
        assert response.status_code == 200
        body = response.json()
        assert len(body["data"]) == count
        assert body["meta"] == {
            "page": page,
            "page_size": 20,
            "total_items": 45,
            "total_pages": 3,
            "has_next": page < 3,
            "has_previous": page > 1,
        }
        ids.extend(row["id"] for row in body["data"])
    assert len(ids) == len(set(ids)) == 45
    repeated = await w["client"].get(
        "/api/v1/organizations",
        params={"search": "pagination school", "page": 2, "page_size": 20},
    )
    assert [row["id"] for row in repeated.json()["data"]] == ids[20:40]
    for params in (
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
        {"search": "a" * 256},
    ):
        assert (
            await w["client"].get("/api/v1/organizations", params=params)
        ).status_code == 422


async def test_organization_search_literal_wildcards_and_relevance(workflow):
    w = workflow
    names = [
        "West School Annex",
        "School",
        "School East",
        "Literal 100%_School",
        "Literal 100X School",
    ]
    for name in names:
        w["db"].add(Organization(name=name, organization_type_id=uuid.UUID(w["type"])))
    await w["db"].flush()
    response = await w["client"].get(
        "/api/v1/organizations", params={"search": "  SCHOOL "}
    )
    rows = response.json()["data"]
    assert [row["name"] for row in rows[:2]] == ["School", "School East"]
    response = await w["client"].get("/api/v1/organizations", params={"search": "%_"})
    assert [row["name"] for row in response.json()["data"]] == ["Literal 100%_School"]
    response = await w["client"].get(
        "/api/v1/organizations", params={"search": "does not exist"}
    )
    assert response.json()["data"] == []
    assert response.json()["meta"]["total_items"] == 0


async def test_case_insensitive_name_ties_have_a_stable_id_order(workflow):
    w = workflow
    kind = OrganizationType(name="Other picker organization", code="OTHER_PICKER")
    w["db"].add(kind)
    await w["db"].flush()
    rows = [
        Organization(
            name="Stable Tied Organization", organization_type_id=uuid.UUID(w["type"])
        ),
        Organization(name="stable tied organization", organization_type_id=kind.id),
    ]
    w["db"].add_all(rows)
    await w["db"].flush()
    ids = []
    for page in (1, 2):
        response = await w["client"].get(
            "/api/v1/organizations",
            params={"search": "stable tied organization", "page": page, "page_size": 1},
        )
        assert response.json()["meta"]["total_items"] == 2
        ids.extend(row["id"] for row in response.json()["data"])
    assert ids == sorted(str(row.id) for row in rows)
