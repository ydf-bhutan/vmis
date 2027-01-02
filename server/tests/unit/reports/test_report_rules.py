import uuid
from datetime import date

import pytest
from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.reports.repositories.queries import attendance_rate, search_pattern
from app.modules.reports.services.consolidation import (
    assert_submittable,
    decide_consolidated_status,
)
from app.modules.reports.services.scope import ROLE_KINDS, report_scope


def test_attendance_rate_uses_registrations_as_denominator():
    assert attendance_rate(3, 4) == 75.0
    assert attendance_rate(0, 0) == 0


def test_attendance_rate_cannot_exceed_one_hundred_percent():
    assert attendance_rate(5, 4) == 100.0


def test_report_search_escapes_sql_wildcards():
    assert search_pattern(r"A_100%\B") == r"%A\_100\%\\B%"


def actor(*roles: str) -> WorkflowActor:
    return WorkflowActor(
        user_id=uuid.uuid4(),
        permissions=frozenset({"reports.read"}),
        roles=frozenset(roles),
        email_verified=True,
    )


def test_report_scope_uses_role_precedence_and_kind_boundaries():
    assert report_scope(actor("ADMIN", "CLUSTER_COORDINATOR"), "consolidated").role == (
        "ADMIN"
    )
    assert report_scope(actor("DZONGKHAG_COORDINATOR"), "clusters").role == (
        "DZONGKHAG_COORDINATOR"
    )
    assert report_scope(actor("CLUSTER_COORDINATOR"), "mine").role == (
        "CLUSTER_COORDINATOR"
    )

    with pytest.raises(HTTPException) as denied:
        report_scope(actor("CLUSTER_COORDINATOR"), "clusters")
    assert denied.value.status_code == 403


def test_coordinator_report_pages_match_their_workflow():
    assert ROLE_KINDS["DZONGKHAG_COORDINATOR"] == {
        "volunteers",
        "events",
        "schools",
        "skills",
        "clusters",
        "submissions",
        "consolidated",
    }
    assert ROLE_KINDS["CLUSTER_COORDINATOR"] == {
        "volunteers",
        "events",
        "schools",
        "skills",
        "mine",
    }


def test_dzongkhag_consolidated_report_workflow():
    assert (
        decide_consolidated_status("DRAFT", "DZONGKHAG_COORDINATOR", "SUBMIT")
        == "SUBMITTED"
    )
    assert decide_consolidated_status("SUBMITTED", "ADMIN", "RETURN") == "RETURNED"
    assert decide_consolidated_status("SUBMITTED", "ADMIN", "APPROVE") == "APPROVED"
    with pytest.raises(ValueError):
        decide_consolidated_status("APPROVED", "ADMIN", "RETURN")


def test_consolidated_submission_requires_sources_and_narrative():
    narrative = {
        "activities": "Activities delivered",
        "achievements": "Outcomes achieved",
        "challenges": "Constraints observed",
        "recommendations": "Follow-up action",
    }
    assert_submittable(
        submitting=True,
        date_from=date(2026, 1, 1),
        today=date(2026, 1, 31),
        source_count=1,
        narrative=narrative,
    )
    with pytest.raises(ValueError, match="at least one"):
        assert_submittable(
            submitting=True,
            date_from=date(2026, 1, 1),
            today=date(2026, 1, 31),
            source_count=0,
            narrative=narrative,
        )
