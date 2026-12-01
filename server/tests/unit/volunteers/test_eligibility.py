"""Participation eligibility combines current account and onboarding records."""

import uuid
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import get_settings
from app.modules.locations.models import Country
from app.modules.users.models import User, UserStatus
from app.modules.volunteers.services import eligibility


@pytest.fixture(autouse=True)
def no_saved_review_policy(monkeypatch):
    from app.modules.onboarding.services import review_policy

    monkeypatch.setattr(
        review_policy,
        "effective_settings",
        AsyncMock(side_effect=lambda db, settings: settings),
    )


@pytest.mark.asyncio
async def test_verified_volunteer_with_active_membership_is_eligible(monkeypatch):
    user_id = uuid.uuid4()
    user = SimpleNamespace(
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
        volunteer_enrolled_at=datetime.now(UTC),
    )
    profile = SimpleNamespace(
        first_name="Sonam",
        date_of_birth=date(2000, 1, 1),
        gender="OTHER",
        phone="+97517123456",
        nationality_country_id=uuid.uuid4(),
        cid_status="NO_CID",
    )
    db = AsyncMock()
    rows = {User: user, Country: SimpleNamespace(is_bhutan=True, is_active=True)}
    db.get.side_effect = lambda model, _id: rows.get(model, profile)
    db.scalar.return_value = SimpleNamespace(status="ACTIVE")
    monkeypatch.setattr(eligibility, "current_consent", AsyncMock(return_value=None))
    monkeypatch.setattr(eligibility, "business_today", lambda: date(2026, 10, 23))
    settings = get_settings().model_copy(
        update={
            "onboarding_consent_policy": "UNDER_AGE",
            "onboarding_allow_independent_volunteers": False,
        }
    )

    result = await eligibility.calculate(db, settings, user_id)

    assert result.eligible_for_participation is True
    assert result.age == 26
    assert result.consent_required is False
    assert result.blocking_reasons == []


@pytest.mark.asyncio
async def test_missing_prerequisites_report_all_blocking_reasons(monkeypatch):
    db = AsyncMock()
    db.get.return_value = None
    db.scalar.return_value = None
    monkeypatch.setattr(eligibility, "current_consent", AsyncMock(return_value=None))
    settings = get_settings().model_copy(
        update={
            "onboarding_consent_policy": "UNDER_AGE",
            "onboarding_allow_independent_volunteers": False,
        }
    )

    result = await eligibility.calculate(db, settings, uuid.uuid4())

    assert result.eligible_for_participation is False
    assert result.blocking_reasons == [
        "ACCOUNT_NOT_ACTIVE",
        "EMAIL_NOT_VERIFIED",
        "VOLUNTEER_ROLE_NOT_ASSIGNED",
        "PROFILE_INCOMPLETE",
        "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("enrolled", [False, True])
async def test_consent_depends_on_volunteer_participation(monkeypatch, enrolled):
    db = AsyncMock()
    user = SimpleNamespace(
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
        volunteer_enrolled_at=datetime.now(UTC) if enrolled else None,
    )
    db.get.side_effect = lambda model, _id: user if model is User else None
    db.scalar.return_value = None
    monkeypatch.setattr(eligibility, "current_consent", AsyncMock(return_value=None))
    settings = get_settings().model_copy(update={"onboarding_consent_policy": "ALL"})
    result = await eligibility.calculate(db, settings, uuid.uuid4())
    assert result.consent_required is enrolled
    assert (
        "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED" in result.blocking_reasons
    ) is enrolled
