"""Reconcile durable certificate work through the existing worker tick."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateRecipient,
    EventCertificateRequest,
    EventRegistration,
)
from app.modules.events.services.certificate_issuance import (
    active_certificate_template,
    issued_certificate_read,
    sign_certificate,
)
from app.modules.events.services.certificate_output import build_certificate_pdf
from app.modules.events.services.certificate_requests import audit_certificate_request
from app.modules.files.services.files import FileService
from app.modules.notifications.schemas import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.service_hours.models import VolunteerAward
from app.modules.users.models import User

logger = logging.getLogger(__name__)


async def _generate_and_notify(
    db: AsyncSession,
    certificate: EventCertificate,
    *,
    subject: str,
    path: str,
) -> None:
    # Only publish a certificate once its approved template renders successfully.
    # Downloads use the same renderer with the immutable signed snapshot.
    document = await asyncio.wait_for(
        build_certificate_pdf(
            db, FileService(db, get_settings()), issued_certificate_read(certificate)
        ),
        timeout=25,
    )
    if not document.startswith(b"%PDF-"):
        raise ValueError("Invalid certificate PDF output")
    db.add(certificate)
    await NotificationService(db).send(
        NotificationSend(
            type="CERTIFICATE_READY",
            category="RECOGNITION",
            title="Your certificate is ready",
            body=f'Your certificate for "{subject}" is ready to download.',
            recipient_ids=[certificate.volunteer_user_id],
            action_path=path,
            idempotency_key=f"certificate-ready:{certificate.id}",
        )
    )


def _outstanding(request: EventCertificateRequest):
    return select(EventCertificateRecipient).where(
        EventCertificateRecipient.request_id == request.id,
        ~select(EventCertificate.id)
        .where(
            EventCertificate.registration_id
            == EventCertificateRecipient.registration_id
        )
        .exists(),
    )


async def generate_next_event_certificate(db: AsyncSession) -> bool:
    request = await db.scalar(
        select(EventCertificateRequest)
        .where(
            EventCertificateRequest.decision == "APPROVED",
            EventCertificateRequest.generation_status == "ISSUING",
        )
        .order_by(EventCertificateRequest.decided_at, EventCertificateRequest.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if request is None:
        await db.rollback()
        return False

    try:
        async with db.begin_nested():
            recipient = await db.scalar(
                _outstanding(request)
                .order_by(EventCertificateRecipient.registration_id)
                .limit(1)
            )
            if recipient is not None:
                event = await db.get(
                    Event,
                    request.event_id,
                    options=[selectinload(Event.event_type)],
                    populate_existing=True,
                )
                registration = await db.get(
                    EventRegistration,
                    recipient.registration_id,
                    options=[
                        selectinload(EventRegistration.volunteer).selectinload(
                            User.profile
                        )
                    ],
                    populate_existing=True,
                )
                assert event is not None and registration is not None
                template = await active_certificate_template(
                    db, request.template_version_id
                )
                if template.html_template is not None:
                    raise ValueError("Unsupported legacy HTML certificate template")
                certificate = sign_certificate(
                    template,
                    registration.volunteer,
                    recipient.verified_hours,
                    event=event,
                    registration_id=registration.id,
                    approved_by_user_id=request.decided_by_user_id,
                )
                await _generate_and_notify(
                    db,
                    certificate,
                    subject=event.title,
                    path=f"/dashboard/volunteer-events/{event.id}",
                )
                request.template_version_id = template.id
                await db.flush()
            if await db.scalar(select(_outstanding(request).exists())) is False:
                request.generation_status = "ISSUED"
                request.issued_at = datetime.now(UTC)
                audit_certificate_request(db, request, "issued", None)
    except Exception as error:  # noqa: BLE001 - preserve durable work without logging private input
        await db.refresh(request)
        request.generation_status = "FAILED"
        audit_certificate_request(db, request, "issuance_failed", None)
        logger.warning(
            "Event certificate generation failed for request %s (%s)",
            request.id,
            type(error).__name__,
        )
    await db.commit()
    return True


async def generate_next_badge_certificate(db: AsyncSession) -> bool:
    award = await db.scalar(
        select(VolunteerAward)
        .where(VolunteerAward.certificate_retry_at <= datetime.now(UTC))
        .order_by(VolunteerAward.certificate_retry_at, VolunteerAward.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if award is None:
        await db.rollback()
        return False

    try:
        async with db.begin_nested():
            if not await db.scalar(
                select(EventCertificate.id).where(
                    EventCertificate.badge_award_id == award.id
                )
            ):
                volunteer = await db.scalar(
                    select(User)
                    .where(User.id == award.volunteer_user_id)
                    .options(selectinload(User.profile))
                )
                assert (
                    volunteer is not None and award.certificate_badge_name is not None
                )
                template = await active_certificate_template(db)
                certificate = sign_certificate(
                    template,
                    volunteer,
                    award.verified_hours_at_award,
                    badge_award_id=award.id,
                    badge_name=award.certificate_badge_name,
                )
                await _generate_and_notify(
                    db,
                    certificate,
                    subject=award.certificate_badge_name,
                    path="/dashboard/volunteer-progress",
                )
            award.certificate_retry_at = None
    except Exception as error:  # noqa: BLE001 - preserve the award and automatically retry
        await db.refresh(award)
        award.certificate_retry_at = datetime.now(UTC) + timedelta(minutes=5)
        logger.warning(
            "Badge certificate generation failed for award %s (%s)",
            award.id,
            type(error).__name__,
        )
    await db.commit()
    return True


async def reconcile_certificates(db: AsyncSession) -> None:
    # Each transaction holds one work lock and commits one recipient at a time.
    # A worker restart can safely resume after any committed recipient.
    for _ in range(4):
        if not await generate_next_event_certificate(db):
            break
    for _ in range(4):
        if not await generate_next_badge_certificate(db):
            break
