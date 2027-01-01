"""Run the Bhutan-only migration on real records in a database of its own."""

import json
import os
import uuid

import pytest
import pytest_asyncio
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import command
from tests.support.environment import validate_test_database_url

TARGET = os.environ.get("TEST_DATABASE_URL")
BEFORE, AFTER = "20270101_0184", "20270102_0185"

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.database,
    pytest.mark.skipif(not TARGET, reason="Requires a disposable test database"),
]


async def migrate(engine, operation, revision):
    # Without an ini file, Alembic leaves the logging setup of pytest alone.
    config = Config()
    config.set_main_option("script_location", "alembic")

    def run(connection):
        config.attributes["connection"] = connection
        operation(config, revision)

    # Alembic opens and commits its own transaction on this connection.
    async with engine.connect() as connection:
        await connection.run_sync(run)


@pytest_asyncio.fixture
async def engine():
    """A new database at the revision before the migration."""
    assert TARGET
    url = make_url(validate_test_database_url(TARGET))
    name = f"vmis_test_bhutan_{uuid.uuid4().hex[:12]}"
    server = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with server.connect() as connection:
        await connection.execute(text(f"CREATE DATABASE {name}"))
    engine = create_async_engine(url.set(database=name))
    try:
        await migrate(engine, command.upgrade, BEFORE)
        yield engine
    finally:
        await engine.dispose()
        async with server.connect() as connection:
            await connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        await server.dispose()


async def insert(db, table, **values):
    values = {
        key: json.dumps(value) if isinstance(value, dict) else value
        for key, value in values.items()
    }
    columns, parameters = ", ".join(values), ", ".join(f":{key}" for key in values)
    await db.execute(
        text(f"INSERT INTO {table} ({columns}) VALUES ({parameters})"), values
    )


async def person(db, name, **profile):
    identifier = uuid.uuid4()
    await insert(
        db,
        "users",
        id=identifier,
        email=f"{name}@example.test",
        username=name,
        password_hash="unused",
        status="ACTIVE",
    )
    await insert(db, "user_profiles", user_id=identifier, first_name=name, **profile)
    return identifier


async def value(engine, sql, **parameters):
    async with engine.connect() as db:
        return await db.scalar(text(sql), parameters)


async def records(db):
    """People, places and work inside and outside Bhutan."""
    ids = {"bhutan": uuid.uuid4(), "india": uuid.uuid4()}
    await db.execute(text("DELETE FROM location_type_parent_rules"))
    await db.execute(text("DELETE FROM locations"))
    await db.execute(text("DELETE FROM location_types"))
    await db.execute(text("DELETE FROM countries"))
    for name in ("bhutan", "india"):
        await insert(
            db,
            "countries",
            id=ids[name],
            name=name.title(),
            is_bhutan=name == "bhutan",
            structured_locations_enabled=True,
        )
    for name, country, code, level in (
        ("dzongkhag", "bhutan", "DZONGKHAG", 10),
        ("gewog", "bhutan", "GEWOG", 20),
        ("state", "india", "STATE", 10),
        ("city", "india", "CITY", 20),
    ):
        ids[name] = uuid.uuid4()
        await insert(
            db,
            "location_types",
            id=ids[name],
            country_id=ids[country],
            code=code,
            name=name,
            category="ADMINISTRATIVE",
            level_order=level,
        )
    for parent, child in (("dzongkhag", "gewog"), ("state", "city")):
        await insert(
            db,
            "location_type_parent_rules",
            parent_type_id=ids[parent],
            child_type_id=ids[child],
        )
    for name, country, kind, parent in (
        ("thimphu", "bhutan", "dzongkhag", None),
        ("paro", "bhutan", "dzongkhag", None),
        ("mewang", "bhutan", "gewog", "thimphu"),
        ("assam", "india", "state", None),
        ("guwahati", "india", "city", "assam"),
    ):
        ids[name] = uuid.uuid4()
        await insert(
            db,
            "locations",
            id=ids[name],
            country_id=ids[country],
            location_type_id=ids[kind],
            parent_id=ids.get(parent),
            name=name.title(),
        )

    ids["citizen"] = await person(
        db,
        "citizen",
        nationality_country_id=ids["bhutan"],
        cid_status="HAS_CID",
        cid="11223344556",
        current_country_id=ids["bhutan"],
        current_location_id=ids["mewang"],
    )
    ids["foreigner"] = await person(
        db,
        "foreigner",
        nationality_country_id=ids["india"],
        current_country_id=ids["india"],
        current_location_id=ids["guwahati"],
        current_address_details="House 4",
        phone="+919876543210",
        bio="Kept",
    )
    ids["newcomer"] = await person(db, "newcomer")

    ids["school_type"] = uuid.uuid4()
    await insert(
        db,
        "organization_types",
        id=ids["school_type"],
        code="MIGRATION_SCHOOL",
        name="Migration school",
    )
    for name, country, location in (
        ("school", "bhutan", "mewang"),
        ("national", "bhutan", None),
        ("abroad", "india", "guwahati"),
    ):
        ids[name] = uuid.uuid4()
        await insert(
            db,
            "organizations",
            id=ids[name],
            organization_type_id=ids["school_type"],
            name=name,
            address_country_id=ids[country],
            address_location_id=ids.get(location),
            status="ACTIVE",
        )
    ids["request"] = uuid.uuid4()
    await insert(
        db,
        "organization_registration_requests",
        id=ids["request"],
        applicant_user_id=ids["newcomer"],
        organization_name="Requested",
        organization_type_id=ids["school_type"],
        address_country_id=ids["bhutan"],
        address_location_id=ids["paro"],
        status="PENDING",
    )

    await insert(
        db,
        "profile_setup_drafts",
        id=uuid.uuid4(),
        user_id=ids["newcomer"],
        step="organization",
        data={
            "personal": {
                "firstName": "New",
                "nationalityCountryId": str(ids["bhutan"]),
                "country": str(ids["bhutan"]),
                "address": "",
                "locationId": str(ids["paro"]),
            },
            "organization": {
                "mode": "request",
                "requestLocation": {
                    "country": str(ids["bhutan"]),
                    "countryCode": "BT",
                    "dzongkhag": str(ids["paro"]),
                },
            },
        },
    )
    await insert(
        db,
        "coordinator_application_drafts",
        id=uuid.uuid4(),
        applicant_user_id=ids["newcomer"],
        kind="cluster",
        data={"country": "Bhutan", "countryCode": "BT", "reason": "Kept"},
    )
    ids["shortlist"] = uuid.uuid4()
    await insert(
        db,
        "volunteer_shortlists",
        id=ids["shortlist"],
        owner_user_id=ids["citizen"],
        name="Shortlist",
    )
    ids["run"] = uuid.uuid4()
    await db.execute(
        text("""
            INSERT INTO shortlist_selection_runs
                (id, shortlist_id, method, algorithm, eligible_count, selected_count,
                 criteria, criteria_labels, pool_digest, shortlist_name, rationale,
                 applied_at)
            VALUES (:id, :shortlist, 'all', 'v1', 1, 1,
                 CAST(:criteria AS jsonb), CAST(:labels AS jsonb), repeat('a', 64),
                 'Shortlist', 'Everyone', now())
        """),
        {
            "id": ids["run"],
            "shortlist": ids["shortlist"],
            "criteria": json.dumps({"country_id": str(ids["bhutan"]), "min_age": 18}),
            "labels": json.dumps({"country_id": "Bhutan", "min_age": "18"}),
        },
    )
    ids["event_type"], ids["event"] = uuid.uuid4(), uuid.uuid4()
    await insert(db, "event_types", id=ids["event_type"], name="Migration event")
    await insert(
        db,
        "events",
        id=ids["event"],
        title="Event",
        event_type_id=ids["event_type"],
        created_by_user_id=ids["citizen"],
    )
    await insert(
        db, "event_organizations", event_id=ids["event"], organization_id=ids["school"]
    )
    await insert(
        db, "event_dzongkhags", event_id=ids["event"], dzongkhag_id=ids["paro"]
    )
    return ids


async def test_upgrade_keeps_people_and_work_and_removes_countries(engine):
    async with engine.begin() as db:
        ids = await records(db)
    reporting = "SELECT array_agg(dzongkhag_id ORDER BY dzongkhag_id) FROM event_reporting_dzongkhags WHERE event_id = :id"
    expected = sorted([ids["thimphu"], ids["paro"]])
    assert await value(engine, reporting, id=ids["event"]) == expected

    # Only an administrator can decide what to do with an institution abroad.
    with pytest.raises(RuntimeError, match="1 Organizations / Institutions outside"):
        await migrate(engine, command.upgrade, AFTER)
    assert await value(engine, "SELECT version_num FROM alembic_version") == BEFORE
    assert await value(engine, "SELECT count(*) FROM countries") == 2

    async with engine.begin() as db:
        await db.execute(
            text("DELETE FROM organizations WHERE id = :id"), {"id": ids["abroad"]}
        )
        cache = await db.scalar(
            text("SELECT array_agg(revision) FROM read_cache_revisions")
        )
    await migrate(engine, command.upgrade, AFTER)

    async with engine.connect() as db:
        people = {
            row.first_name: row
            for row in await db.execute(text("SELECT * FROM user_profiles"))
        }
        draft = await db.scalar(text("SELECT data FROM profile_setup_drafts"))
        application = await db.scalar(
            text("SELECT data FROM coordinator_application_drafts")
        )
        run = (
            await db.execute(
                text("SELECT criteria, criteria_labels FROM shortlist_selection_runs")
            )
        ).one()
        places = set(await db.scalars(text("SELECT name FROM locations")))
        types = set(await db.scalars(text("SELECT code FROM location_types")))
        left = list(
            await db.scalars(
                text("""
                    SELECT table_name || '.' || column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND column_name LIKE '%country%'
                """)
            )
        )
    citizen, foreigner = people["citizen"], people["foreigner"]
    assert (citizen.cid_status, citizen.cid) == ("HAS_CID", "11223344556")
    assert citizen.current_location_id == ids["mewang"]
    assert (foreigner.cid_status, foreigner.cid) == ("NO_CID", None)
    assert foreigner.current_location_id is None
    assert (foreigner.phone, foreigner.bio) == ("+919876543210", "Kept")
    # Someone who never answered is still asked.
    assert people["newcomer"].cid_status is None
    assert draft == {
        "personal": {"firstName": "New", "locationId": str(ids["paro"])},
        "organization": {
            "mode": "request",
            "requestLocation": {"dzongkhag": str(ids["paro"])},
        },
    }
    assert application == {"reason": "Kept"}
    assert run == ({"min_age": 18}, {"min_age": "18"})
    assert places == {"Thimphu", "Paro", "Mewang"}
    assert types == {"DZONGKHAG", "GEWOG"}
    assert left == []
    assert await value(engine, "SELECT to_regclass('countries')") is None
    assert await value(engine, reporting, id=ids["event"]) == expected
    assert (
        await value(
            engine,
            "SELECT address_location_id FROM organizations WHERE id = :id",
            id=ids["school"],
        )
        == ids["mewang"]
    )
    assert (
        await value(
            engine,
            "SELECT count(*) FROM read_cache_revisions WHERE domain = 'network' AND revision = ANY(:old)",
            old=cache,
        )
        == 0
    )

    with pytest.raises(RuntimeError, match="backup"):
        await migrate(engine, command.downgrade, BEFORE)


async def test_public_map_cache_still_follows_profiles_and_places(engine):
    async with engine.begin() as db:
        ids = await records(db)
        await db.execute(
            text("DELETE FROM organizations WHERE id = :id"), {"id": ids["abroad"]}
        )
    await migrate(engine, command.upgrade, AFTER)
    triggers = """
        SELECT array_agg(c.relname::text ORDER BY c.relname)
        FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
        WHERE t.tgname = 'read_cache_network_revision'
          AND c.relname IN ('locations', 'organizations', 'user_profiles')
    """
    assert await value(engine, triggers) == [
        "locations",
        "organizations",
        "user_profiles",
    ]
    revisions = "SELECT array_agg(revision ORDER BY shard) FROM read_cache_revisions WHERE domain = 'network'"
    for statement in (
        "UPDATE user_profiles SET current_location_id = :paro WHERE user_id = :citizen",
        "UPDATE locations SET name = 'Mewang Gewog' WHERE id = :mewang",
        "UPDATE organizations SET address_location_id = :paro WHERE id = :school",
    ):
        before = await value(engine, revisions)
        async with engine.begin() as db:
            await db.execute(
                text(statement),
                {key: value for key, value in ids.items() if f":{key}" in statement},
            )
        assert await value(engine, revisions) != before, statement
