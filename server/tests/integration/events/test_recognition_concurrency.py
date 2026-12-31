"""Independent PostgreSQL connections for event and recognition races."""

import asyncio
import json
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.badge_rules.models import RecognitionLevel, RecognitionRule
from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment
from app.modules.event_types.models import EventType
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateDocument,
    EventCertificateRecipient,
    EventCertificateRequest,
    EventRegistration,
)
from app.modules.events.schemas.attendance import (
    EventAttendanceScanInput,
    EventAttendanceUpdateInput,
)
from app.modules.events.services import attendance as attendance_service
from app.modules.events.services import attendance_scans as attendance_scans_service
from app.modules.events.services import certificate_generation, certificate_signing
from app.modules.events.services import (
    certificate_request_views as certificate_request_views_service,
)
from app.modules.events.services import (
    certificate_requests as certificate_requests_service,
)
from app.modules.events.services import certificate_signatures as certificate_issuance
from app.modules.events.services import event_drafts as event_drafts_service
from app.modules.events.services import registrations as registrations_service
from app.modules.locations.models import Country, Location, LocationType
from app.modules.roles.models import Role, UserRole
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourAction,
    ServiceHourRecord,
    VolunteerAward,
)
from app.modules.service_hours.services import badge_awards as badge_awards_service
from app.modules.service_hours.services import service_hours as service_hours_service
from app.modules.users.models import User, UserProfile, UserStatus


@pytest.mark.asyncio
async def test_capacity_checkout_awards_and_issuance_serialize(
    integration_engine, monkeypatch
):
    owner_id, coordinator_id, first_id, second_id, type_id = (
        uuid.uuid4() for _ in range(5)
    )
    user_ids = [owner_id, coordinator_id, first_id, second_id]
    event_ids = [uuid.uuid4() for _ in range(2)]
    level_id, rule_id = uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    settings = get_settings().model_copy(
        update={
            "onboarding_consent_policy": "NONE",
            "onboarding_allow_independent_volunteers": True,
            "certificate_signing_private_key_pem": SecretStr(
                Ed25519PrivateKey.generate()
                .private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
                .decode()
            ),
        }
    )
    monkeypatch.setattr(certificate_issuance, "get_settings", lambda: settings)
    monkeypatch.setattr(certificate_signing, "get_settings", lambda: settings)

    async def register(event_id, user_id):
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            try:
                return await registrations_service.register_for_event(
                    db, event_id, user_id, settings=settings
                )
            except HTTPException as error:
                return error

    async def scan(event_id, user_id, action):
        payload = EventAttendanceScanInput(
            qr_payload=json.dumps(
                {
                    "type": "VMIS_EVENT_ATTENDANCE",
                    "version": 1,
                    "event_id": str(event_id),
                    "action": action,
                }
            )
        )
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            return await attendance_scans_service.scan_event_attendance(
                db, payload, user_id
            )

    async def request_certificates():
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            return await certificate_requests_service.submit_certificate_request(
                db,
                event_ids[0],
                coordinator_id,
                "Recognize verified volunteer service.",
            )

    async def approve(request_id, version):
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            return await certificate_requests_service.decide_certificate_request(
                db,
                request_id,
                owner_id,
                recipient_version=version,
            )

    async def issue():
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            return await certificate_generation.generate_next_event_certificate(db)

    async def issue_badge():
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            return await certificate_generation.generate_next_badge_certificate(db)

    async def confirm(event_id, user_id):
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            event = await event_drafts_service.get_event(db, event_id, lock=True)
            assert event is not None
            registration = await db.scalar(
                select(EventRegistration).where(
                    EventRegistration.event_id == event_id,
                    EventRegistration.volunteer_user_id == user_id,
                )
            )
            assert registration is not None
            return await attendance_service.update_participant_attendance(
                db,
                event,
                registration.id,
                EventAttendanceUpdateInput(action="PRESENT"),
                owner_id,
            )

    try:
        async with AsyncSession(integration_engine) as db:
            nationality = await db.scalar(
                select(Country.id).where(Country.is_bhutan.is_(True))
            )
            assert nationality is not None
            db.add_all(
                [
                    User(
                        id=user_id,
                        email=f"{user_id}@event-race.example",
                        username=str(user_id),
                        password_hash="unused-auth",
                        status=UserStatus.ACTIVE,
                        email_verified_at=now,
                        volunteer_enrolled_at=now,
                    )
                    for user_id in user_ids
                ]
            )
            db.add(EventType(id=type_id, name=f"Concurrency {type_id}", is_active=True))
            db.add(
                RecognitionLevel(
                    id=level_id,
                    code=f"RACE_{level_id.hex[:16]}",
                    name="Concurrency test badge",
                )
            )
            await db.flush()
            admin_role_id = await db.scalar(select(Role.id).where(Role.code == "ADMIN"))
            assert admin_role_id
            db.add(UserRole(user_id=owner_id, role_id=admin_role_id))
            coordinator_role = await db.scalar(
                select(Role.id).where(Role.code == "DZONGKHAG_COORDINATOR")
            )
            area = await db.scalar(
                select(Location.id)
                .join(LocationType, LocationType.id == Location.location_type_id)
                .where(LocationType.code == "DZONGKHAG")
                .limit(1)
            )
            assert coordinator_role and area
            db.add_all(
                [
                    UserRole(user_id=coordinator_id, role_id=coordinator_role),
                    AdministrativeAreaCoordinatorAssignment(
                        user_id=coordinator_id,
                        administrative_area_id=area,
                        started_at=now - timedelta(days=1),
                        assigned_by_user_id=owner_id,
                        source="ADMIN_MANUAL",
                    ),
                ]
            )
            db.add(
                RecognitionRule(
                    id=rule_id,
                    recognition_level_id=level_id,
                    eligible_user_type="VOLUNTEER",
                    measurement_type="VERIFIED_VOLUNTEER_HOURS",
                    award_method="AUTOMATIC",
                    award_certificate_when_earned=True,
                    threshold_value=Decimal(2),
                    effective_at=now - timedelta(days=1),
                )
            )
            db.add_all(
                [
                    UserProfile(
                        user_id=user_id,
                        first_name="Synthetic",
                        date_of_birth=date(2000, 1, 1),
                        phone="+97517123456",
                        gender="OTHER",
                        nationality_country_id=nationality,
                        cid_status="NO_CID",
                    )
                    for user_id in user_ids
                ]
            )
            db.add_all(
                [
                    Event(
                        id=event_id,
                        title="Concurrency test",
                        event_type_id=type_id,
                        created_by_user_id=owner_id,
                        status="OPEN",
                        published_at=now,
                        # The winner joins both events, so they cannot overlap.
                        start_at=now + timedelta(hours=2, days=index),
                        end_at=now + timedelta(hours=3, days=index),
                        registration_closes_at=now + timedelta(hours=1),
                        service_hours=Decimal(1),
                        capacity=1 if index == 0 else None,
                    )
                    for index, event_id in enumerate(event_ids)
                ]
            )
            await db.flush()
            db.add(
                CoordinatorServiceContribution(
                    event_id=event_ids[0],
                    user_id=coordinator_id,
                    manages_event=True,
                )
            )
            await db.commit()

        contenders = await asyncio.gather(
            register(event_ids[0], first_id), register(event_ids[0], second_id)
        )
        assert sorted(
            result.status_code if isinstance(result, HTTPException) else 201
            for result in contenders
        ) == [201, 409]
        winner = first_id if not isinstance(contenders[0], HTTPException) else second_id
        retries = await asyncio.gather(
            register(event_ids[0], winner), register(event_ids[0], winner)
        )
        assert retries[0] == retries[1] and not isinstance(retries[0], HTTPException)
        assert not isinstance(await register(event_ids[1], winner), HTTPException)

        async with AsyncSession(integration_engine) as db:
            await db.execute(
                update(Event)
                .where(Event.id.in_(event_ids))
                .values(
                    start_at=now - timedelta(minutes=30),
                    end_at=now + timedelta(minutes=30),
                    registration_closes_at=now - timedelta(hours=1),
                )
            )
            await db.commit()
        check_ins = await asyncio.gather(
            *(scan(event_ids[0], winner, "CHECK_IN") for _ in range(2))
        )
        assert check_ins[0] == check_ins[1]
        await scan(event_ids[1], winner, "CHECK_IN")

        lock_credit = badge_awards_service.lock_volunteer_credit
        credits_ready = asyncio.Barrier(2)

        async def synchronized_lock(db, user_id):
            await asyncio.wait_for(credits_ready.wait(), timeout=10)
            await lock_credit(db, user_id)

        scans = await asyncio.gather(
            *(scan(event_id, winner, "CHECK_OUT") for event_id in event_ids)
        )
        assert all(result.attendance_review_required for result in scans)
        async with AsyncSession(integration_engine) as db:
            assert (
                await db.scalar(
                    select(func.count(ServiceHourRecord.id)).where(
                        ServiceHourRecord.event_id.in_(event_ids)
                    )
                )
                == 0
            )

        async with AsyncSession(integration_engine) as db:
            # Overlapping time counts once, so place the second hour before the first.
            await db.execute(
                update(Event)
                .where(Event.id == event_ids[1])
                .values(
                    start_at=now - timedelta(minutes=90),
                    end_at=now - timedelta(minutes=30),
                )
            )
            await db.commit()

        with monkeypatch.context() as patch:
            for module in (service_hours_service, badge_awards_service):
                patch.setattr(module, "lock_volunteer_credit", synchronized_lock)
            await asyncio.gather(*(confirm(event_id, winner) for event_id in event_ids))
        await asyncio.gather(
            *(scan(event_ids[0], winner, "CHECK_OUT") for _ in range(2))
        )

        async with AsyncSession(integration_engine) as db:
            assert (
                await db.scalar(
                    select(func.count(ServiceHourRecord.id)).where(
                        ServiceHourRecord.event_id.in_(event_ids)
                    )
                )
                == 2
            )
            award = await db.scalar(
                select(VolunteerAward).where(
                    VolunteerAward.recognition_rule_id == rule_id
                )
            )
            assert award is not None and award.verified_hours_at_award == 2
            await db.execute(
                update(Event)
                .where(Event.id.in_(event_ids))
                .values(end_at=now - timedelta(seconds=1))
            )
            await db.commit()

        submissions = await asyncio.gather(
            request_certificates(), request_certificates()
        )
        assert submissions[0].id == submissions[1].id
        request_id = submissions[0].id
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            review = await certificate_request_views_service.review_details(
                db, request_id
            )
        assert review.recipient_version is not None
        decisions = await asyncio.gather(
            approve(request_id, review.recipient_version),
            approve(request_id, review.recipient_version),
        )
        assert [result.status for result in decisions] == ["ISSUING", "ISSUING"]

        async def built_pdfs(documents, *, landscape=True):
            return [b"%PDF-test" for _ in documents]

        monkeypatch.setattr(
            certificate_generation, "render_certificate_pdfs", built_pdfs
        )
        issued = await asyncio.gather(issue(), issue())
        assert sorted(issued) == [False, True]
        badge_issued = await asyncio.gather(issue_badge(), issue_badge())
        assert sorted(badge_issued) == [False, True]

        async def render():
            async with AsyncSession(integration_engine, expire_on_commit=False) as db:
                return await certificate_generation.render_pending_certificate_pdfs(db)

        # Leases keep two workers from rendering the same certificate.
        await asyncio.gather(render(), render())
        async with AsyncSession(integration_engine) as db:
            documents = await db.scalar(
                select(func.count(EventCertificateDocument.certificate_id))
                .join(
                    EventCertificate,
                    EventCertificate.id == EventCertificateDocument.certificate_id,
                )
                .where(EventCertificate.volunteer_user_id.in_(user_ids))
            )
            assert documents == 2
        async with AsyncSession(integration_engine) as db:
            assert (
                await db.scalar(
                    select(func.count(EventCertificate.id)).where(
                        EventCertificate.event_id.in_(event_ids)
                    )
                )
                == 1
            )
            assert (
                await db.scalar(
                    select(func.count(EventCertificate.id)).where(
                        EventCertificate.badge_award_id.is_not(None),
                        EventCertificate.volunteer_user_id == winner,
                    )
                )
                == 1
            )
    finally:
        async with AsyncSession(integration_engine) as db:
            await db.execute(
                delete(EventCertificateDocument).where(
                    EventCertificateDocument.certificate_id.in_(
                        select(EventCertificate.id).where(
                            EventCertificate.volunteer_user_id.in_(user_ids)
                        )
                    )
                )
            )
            await db.execute(
                delete(EventCertificate).where(
                    EventCertificate.volunteer_user_id.in_(user_ids)
                )
            )
            await db.execute(
                delete(EventCertificateRecipient).where(
                    EventCertificateRecipient.event_id.in_(event_ids)
                )
            )
            await db.execute(
                delete(EventCertificateRequest).where(
                    EventCertificateRequest.event_id.in_(event_ids)
                )
            )
            await db.execute(
                delete(CoordinatorServiceContribution).where(
                    CoordinatorServiceContribution.event_id.in_(event_ids)
                )
            )
            await db.execute(
                delete(AdministrativeAreaCoordinatorAssignment).where(
                    AdministrativeAreaCoordinatorAssignment.user_id == coordinator_id
                )
            )
            await db.execute(
                delete(ServiceHourAction).where(
                    ServiceHourAction.service_hour_record_id.in_(
                        select(ServiceHourRecord.id).where(
                            ServiceHourRecord.event_id.in_(event_ids)
                        )
                    )
                )
            )
            await db.execute(
                delete(ServiceHourRecord).where(
                    ServiceHourRecord.event_id.in_(event_ids)
                )
            )
            await db.execute(
                delete(VolunteerAward).where(
                    VolunteerAward.volunteer_user_id.in_(user_ids)
                )
            )
            await db.execute(
                delete(RecognitionRule).where(RecognitionRule.id == rule_id)
            )
            await db.execute(
                delete(RecognitionLevel).where(RecognitionLevel.id == level_id)
            )
            await db.execute(
                delete(EventRegistration).where(
                    EventRegistration.event_id.in_(event_ids)
                )
            )
            await db.execute(delete(Event).where(Event.id.in_(event_ids)))
            await db.execute(delete(EventType).where(EventType.id == type_id))
            await db.execute(
                delete(UserProfile).where(UserProfile.user_id.in_(user_ids))
            )
            await db.execute(delete(User).where(User.id.in_(user_ids)))
            await db.commit()
