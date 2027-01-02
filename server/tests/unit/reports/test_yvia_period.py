import uuid
from datetime import date
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from pydantic import ValidationError

from app.modules.events.services.report_export import NS
from app.modules.reports.schemas.yvia_period import (
    Activity,
    PeriodEvidence,
    PeriodKey,
    PeriodNarrative,
    PeriodReport,
)
from app.modules.reports.services.yvia_export import build_period_docx
from app.modules.reports.services.yvia_period import allowed_actions


def test_yvia_export_lists_two_events_and_uses_programme_registrations():
    key = PeriodKey(
        organization_id=uuid.uuid4(),
        date_from=date(2026, 1, 1),
        date_to=date(2026, 1, 31),
    )
    activities = [
        Activity(
            event_id=uuid.uuid4(),
            title=title,
            day=key.date_from,
            location="School hall",
            male=3,
            female=4,
            total=8,
            partners="Parents & teachers",
            outcomes="Finished",
            initiative=[""] * 6,
            annexes=["activity.jpg"],
            shared=False,
        )
        for title in ["School cleanup", "Community outreach"]
    ]
    evidence = PeriodEvidence(
        organization="Fixture School",
        dzongkhags=["Thimphu"],
        activities=activities,
        missing_reports=0,
        new_volunteers=2,
        cumulative_volunteers=29,
        new_coordinators=1,
        cumulative_coordinators=4,
    )
    docx = build_period_docx(
        key,
        PeriodReport(
            version=1,
            status="DRAFT",
            organization="Fixture School",
            narrative=PeriodNarrative(
                overview="Activities this month",
                funds_raised="10.00",
                funds_received="25",
                expenditure="5",
            ),
            evidence=evidence,
            actions=["save"],
        ),
    )
    with ZipFile(BytesIO(docx)) as package:
        body = ET.fromstring(package.read("word/document.xml"))
    tables = body.findall(".//w:tbl", NS)
    activity_rows = tables[0].findall("w:tr", NS)[1:]
    assert len(activity_rows) == 2
    for row, activity in zip(activity_rows, activities, strict=True):
        content = [node.text for node in row.findall(".//w:t", NS)]
        assert activity.title in content
        assert "Total: 8" in content
        assert "Other / unrecorded: 1" in content
    registrations = [node.text for node in tables[2].findall(".//w:t", NS)]
    assert {"2", "29", "1", "4"} <= set(registrations)
    assert "Nu. 30.00" in [node.text for node in tables[3].findall(".//w:t", NS)]


def test_yvia_period_validation_and_review_sequence():
    with pytest.raises(ValidationError):
        PeriodKey(
            organization_id=uuid.uuid4(),
            date_from=date(2026, 1, 1),
            date_to=date(2027, 1, 2),
        )
    assert allowed_actions("CLUSTER_COORDINATOR", "RETURNED") == ["save", "submit"]
    assert allowed_actions("ADMIN", "DZONGKHAG_REVIEW") == []
    assert allowed_actions("DZONGKHAG_COORDINATOR", "DZONGKHAG_REVIEW") == [
        "forward",
        "return",
    ]
    assert allowed_actions("ADMIN", "ADMIN_REVIEW") == ["approve", "return"]
