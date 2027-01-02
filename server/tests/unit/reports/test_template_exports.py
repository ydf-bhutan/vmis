from datetime import date
from io import BytesIO
from uuid import uuid4
from zipfile import ZipFile

from openpyxl import load_workbook

from app.modules.reports.schemas.annual_work_plan import PlanAction, PlanView
from app.modules.reports.schemas.upshift import (
    CountBreakdown,
    MonthKey,
    Project,
    UpshiftReport,
)
from app.modules.reports.services.annual_work_plan import (
    action_status,
    build_plan_workbook,
)
from app.modules.reports.services.upshift_exports import monthly_pptx, progress_docx


def test_awp_export_preserves_schedule_and_writes_user_text_as_text():
    action = PlanAction(
        name="=1+1",
        responsible="Fixture team",
        start_month=2,
        due_on=date(2026, 3, 31),
        amount="400",
        funding_source="YDF",
    )
    assert action_status(action, date(2026, 3, 31)) == "Planned"
    assert action_status(action, date(2026, 4, 1)) == "Overdue"
    book = load_workbook(
        BytesIO(
            build_plan_workbook(
                2026,
                PlanView(
                    actions=[action] * 10,
                    statuses=["Overdue"] * 10,
                ),
            )
        )
    )
    sheet = book["Sheet1"]
    assert sheet["B11"].value == "=1+1" and sheet["B11"].data_type == "s"
    assert sheet["E11"].fill.fgColor.rgb == sheet["V7"].fill.fgColor.rgb
    assert sheet["P11"].value == 400
    assert sheet["B20"].value == "=1+1"
    assert "Prepared by" in sheet["B21"].value
    book.close()


def test_upshift_exports_keep_cumulative_and_monthly_data_separate_and_paginate_projects():
    key = MonthKey(organization_id=uuid4(), month=date(2026, 1, 1))
    report = UpshiftReport(
        organization="Fixture School",
        can_edit=True,
        focal_person="Fixture Focal",
        monthly_engaged=CountBreakdown(male=2, female=3),
        cumulative_reached=CountBreakdown(male=20, female=30),
        projects=[
            Project(
                name=f"Fixture project {i}",
                problem="Waste sorting",
                solution="Reusable bins",
                stage="Pilot",
            )
            for i in range(1, 6)
        ],
        budget_received="2400",
        budget_used="1200",
    )
    with ZipFile(BytesIO(monthly_pptx(key, report))) as deck:
        assert b"Total: 5" in deck.read("ppt/slides/slide2.xml")
        assert b"Fixture project 5" in deck.read("ppt/slides/slide12.xml")
        assert b"Team Eco-Youth" not in deck.read("ppt/slides/slide7.xml")
        assert b"rIdVmis12" in deck.read("ppt/_rels/presentation.xml.rels")
    with ZipFile(BytesIO(progress_docx(key, report))) as document:
        xml = document.read("word/document.xml")
        assert b"Total: 50" in xml
        assert b"50.0%" in xml
        assert b"Fixture Focal" in xml
