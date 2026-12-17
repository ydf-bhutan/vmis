"""Aggregate public map totals without connecting to an application database."""

import uuid
from collections import namedtuple
from unittest.mock import AsyncMock

import pytest

from app.modules.locations.repositories.network_repository import overview
from app.modules.users.models.enums import GenderCode


@pytest.mark.asyncio
async def test_network_rolls_up_geography_and_deduplicates_coordinators():
    country_id = uuid.uuid4()
    district_a, district_b, gewog_a, chiwog_a = (uuid.uuid4() for _ in range(4))
    coordinator_a, coordinator_b, coordinator_c = (uuid.uuid4() for _ in range(3))
    AreaRow = namedtuple("AreaRow", "id parent_id name type_code")
    db = AsyncMock()
    db.scalar.side_effect = [country_id, 2]
    db.execute.side_effect = [
        [
            AreaRow(district_a, None, "Alpha", "DZONGKHAG"),
            AreaRow(district_b, None, "Beta", "DZONGKHAG"),
            AreaRow(gewog_a, district_a, "First", "GEWOG"),
            AreaRow(chiwog_a, gewog_a, "Small", "CHIWOG"),
        ],
        [
            (chiwog_a, GenderCode.MALE, 2),
            (gewog_a, GenderCode.FEMALE, 1),
            (district_b, GenderCode.FEMALE, 3),
            (None, None, 4),
        ],
        [(chiwog_a, "SCHOOL", 1), (district_b, "NGO", 2), (None, "SCHOOL", 1)],
        [(uuid.uuid4(), chiwog_a), (uuid.uuid4(), district_b)],
        [
            (coordinator_a, chiwog_a),
            (coordinator_a, district_b),
            (coordinator_b, district_b),
        ],
        [(coordinator_a, district_a), (coordinator_c, district_a)],
        [(district_a, 1), (district_b, 2)],
    ]

    summary, details = await overview(db)

    assert summary.national.volunteers == 10
    assert summary.national.male_volunteers == 2
    assert summary.national.female_volunteers == 4
    assert summary.national.organizations == 4
    assert summary.national.schools == 2
    assert summary.national.clusters == 2
    assert summary.national.coordinators == 3
    assert summary.national.events == 2
    assert [item.id for item in summary.dzongkhags] == [district_a, district_b]
    assert details[district_a].counts.volunteers == 3
    assert details[district_a].counts.coordinators == 2
    assert details[district_a].gewog_count == 1
    assert details[district_a].chiwog_count == 1
    assert details[district_a].gewogs[0].id == gewog_a
    assert details[district_a].gewogs[0].volunteers == 3
    assert details[district_a].gewogs[0].chiwogs[0].id == chiwog_a
    assert details[district_a].gewogs[0].chiwogs[0].volunteers == 2
    assert details[district_b].counts.volunteers == 3
    assert details[district_b].counts.coordinators == 2
    assert details[district_b].counts.events == 2


@pytest.mark.asyncio
async def test_network_rolls_up_thromde_and_demkhong_volunteers():
    country_id = uuid.uuid4()
    district, gewog, thromde, demkhong = (uuid.uuid4() for _ in range(4))
    AreaRow = namedtuple("AreaRow", "id parent_id name type_code")
    db = AsyncMock()
    db.scalar.side_effect = [country_id, 0]
    db.execute.side_effect = [
        [
            AreaRow(district, None, "Thimphu", "DZONGKHAG"),
            AreaRow(gewog, district, "Chang", "GEWOG"),
            AreaRow(thromde, district, "Thimphu Thromde", "THROMDE"),
            AreaRow(demkhong, thromde, "Motithang", "DEMKHONG"),
        ],
        [(demkhong, GenderCode.FEMALE, 2), (thromde, GenderCode.MALE, 1)],
        [],
        [],
        [],
        [],
        [],
    ]

    summary, details = await overview(db)

    assert summary.dzongkhags[0].thromde_count == 1
    assert summary.dzongkhags[0].demkhong_count == 1
    assert details[district].counts.volunteers == 3
    assert details[district].gewog_count == 1
    assert details[district].gewogs[0].volunteers == 0
    assert details[district].thromdes[0].volunteers == 3
    assert details[district].thromdes[0].demkhongs[0].name == "Motithang"
    assert details[district].thromdes[0].demkhongs[0].volunteers == 2


@pytest.mark.asyncio
async def test_network_returns_empty_when_bhutan_is_not_configured():
    db = AsyncMock()
    db.scalar.return_value = None

    summary, details = await overview(db)

    assert summary.national.volunteers == 0
    assert summary.dzongkhags == []
    assert details == {}
    db.execute.assert_not_awaited()
