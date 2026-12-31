"""Reconcile durable certificate work through the existing worker tick.

Issuance happens in two phases so no database lock is held while Chromium
renders a PDF:

1. A short transaction signs the next certificate and commits it as PENDING.
2. Pending certificates are leased, rendered in one browser session with no
   locks held, and stored in a second short transaction that marks them READY
   and notifies the volunteer. Failures retry with backoff.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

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
    sign_certificate,
)
from app.modules.events.services.certificate_output import (
    certificate_html,
    save_certificate_pdf,
)
from app.modules.events.services.certificate_pdf import render_certificate_pdfs
from app.modules.events.services.certificate_requests import audit_certificate_request
from app.modules.events.services.certificate_signatures import facts_for
from app.modules.files.services.files import FileService
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.service_hours.models import VolunteerAward
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.users.models import User

logger = logging.getLogger(__name__)

PDF_LEASE = timedelta(minutes=3)
PDF_BATCH = 4
# After this many failed renders the event request is marked FAILED so an
# administrator sees it and can choose Retry issuance.
PDF_ATTEMPTS_BEFORE_FAILURE = 5


def _outstanding(request_id: Any):
    return select(EventCertificateRecipient).where(
        EventCertificateRecipient.request_id == request_id,
        ~select(EventCertificate.id)
        .where(
            EventCertificate.registration_id
            == EventCertificateRecipient.registration_id
        )
        .exists(),
    )


def _pending_pdfs(request_id: Any):
    return (
        select(EventCertificate.id)
        .join(
            EventCertificateRecipient,
            EventCertificateRecipient.registration_id
            == EventCertificate.registration_id,
        )
        .where(
            EventCertificateRecipient.request_id == request_id,
            EventCertificate.status == "ISSUED",
            EventCertificate.pdf_status == "PENDING",
        )
    )


async def _record_failure(db: AsyncSession, request: EventCertificateRequest) -> None:
    """Stop the request until someone retries, and tell the person who approved it."""
    request.generation_status = "FAILED"
    await audit_certificate_request(db, request, "issuance_failed", None)
    if request.decided_by_user_id is None:
        return
    title = await db.scalar(select(Event.title).where(Event.id == request.event_id))
    await NotificationService(db).send(
        NotificationSend(
            type="EVENT_CERTIFICATES_FAILED",
            category="WORKFLOW",
            title="Certificates could not be created",
            body=f'Some certificates for "{title}" could not be created. Open the request and select Retry issuance. If it fails again, tell your VMIS administrator.',
            channels=["IN_APP"],
            recipient_ids=[request.decided_by_user_id],
            action_path=f"/dashboard/certificate-requests/{request.id}",
            # Each retry can fail again and is worth telling them about.
            idempotency_key=f"event-certificates:{request.id}:failed:{uuid.uuid4()}",
        )
    )


async def generate_next_event_certificate(db: AsyncSession) -> bool:
    """Sign one outstanding event certificate. Returns False when idle."""
    request = await db.scalar(
        select(EventCertificateRequest)
        .where(
            EventCertificateRequest.decision == "APPROVED",
            EventCertificateRequest.generation_status == "ISSUING",
            _outstanding(EventCertificateRequest.id).exists(),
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
                _outstanding(request.id)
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
                    db, "EVENT", request.template_version_id
                )
                db.add(
                    await sign_certificate(
                        db,
                        template,
                        registration.volunteer,
                        recipient.verified_hours,
                        event=event,
                        registration_id=registration.id,
                        approved_by_user_id=request.decided_by_user_id,
                    )
                )
                request.template_version_id = template.id
                await db.flush()
    except Exception as error:  # noqa: BLE001 - preserve durable work without logging private input
        await db.refresh(request)
        await _record_failure(db, request)
        logger.warning(
            "Event certificate signing failed for request %s (%s)",
            request.id,
            type(error).__name__,
        )
    await db.commit()
    return True


async def generate_next_badge_certificate(db: AsyncSession) -> bool:
    """Sign one due badge certificate. Returns False when idle."""
    award = await db.scalar(
        select(VolunteerAward)
        .where(
            VolunteerAward.certificate_retry_at <= datetime.now(UTC),
            # A hidden badge waits; it is issued if the setting is turned on.
            counts_toward_hours(
                VolunteerAward.volunteer_user_id, VolunteerAward.awarded_at
            ),
        )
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
                template = await active_certificate_template(db, "BADGE")
                db.add(
                    await sign_certificate(
                        db,
                        template,
                        volunteer,
                        award.verified_hours_at_award,
                        badge_award_id=award.id,
                        badge_name=award.certificate_badge_name,
                    )
                )
                await db.flush()
            award.certificate_retry_at = None
    except Exception as error:  # noqa: BLE001 - preserve the award and automatically retry
        await db.refresh(award)
        award.certificate_retry_at = datetime.now(UTC) + timedelta(minutes=5)
        logger.warning(
            "Badge certificate signing failed for award %s (%s)",
            award.id,
            type(error).__name__,
        )
    await db.commit()
    return True


async def _lease_pending_pdfs(db: AsyncSession) -> list[uuid.UUID]:
    now = datetime.now(UTC)
    rows = list(
        await db.scalars(
            select(EventCertificate)
            .where(
                EventCertificate.status == "ISSUED",
                EventCertificate.pdf_status == "PENDING",
                EventCertificate.pdf_retry_at <= now,
            )
            .order_by(EventCertificate.pdf_retry_at, EventCertificate.id)
            .with_for_update(skip_locked=True)
            .limit(PDF_BATCH)
        )
    )
    for row in rows:
        row.pdf_retry_at = now + PDF_LEASE
    ids = [row.id for row in rows]
    await db.commit()
    return ids


async def _request_for(db: AsyncSession, row: EventCertificate):
    if row.registration_id is None:
        return None
    return await db.scalar(
        select(EventCertificateRequest)
        .join(
            EventCertificateRecipient,
            EventCertificateRecipient.request_id == EventCertificateRequest.id,
        )
        .where(EventCertificateRecipient.registration_id == row.registration_id)
        .with_for_update()
    )


async def _record_render_failure(
    db: AsyncSession, certificate_id: uuid.UUID, error: BaseException
) -> None:
    await db.rollback()
    row = await db.get(
        EventCertificate, certificate_id, with_for_update=True, populate_existing=True
    )
    if row is None or row.pdf_status != "PENDING":
        await db.rollback()
        return
    row.pdf_attempts += 1
    delay = min(timedelta(minutes=2**row.pdf_attempts), timedelta(hours=1))
    row.pdf_retry_at = datetime.now(UTC) + delay
    if row.pdf_attempts >= PDF_ATTEMPTS_BEFORE_FAILURE:
        request = await _request_for(db, row)
        if request is not None and request.generation_status != "FAILED":
            await _record_failure(db, request)
    logger.warning(
        "Certificate PDF rendering failed for certificate %s (%s), attempt %s",
        certificate_id,
        type(error).__name__,
        row.pdf_attempts,
    )
    await db.commit()


async def _publish(db: AsyncSession, row: EventCertificate) -> None:
    facts = facts_for(row)
    subject = facts.subject if facts else "your volunteering"
    await NotificationService(db).send(
        NotificationSend(
            type="CERTIFICATE_READY",
            category="RECOGNITION",
            title="Your certificate is ready",
            body=f'Your certificate for "{subject}" is ready to download.',
            recipient_ids=[row.volunteer_user_id],
            action_path=(
                f"/dashboard/volunteer-events/{row.event_id}"
                if row.event_id
                else "/dashboard/volunteer-progress"
            ),
            idempotency_key=f"certificate-ready:{row.id}",
        )
    )


async def render_pending_certificate_pdfs(db: AsyncSession) -> int:
    """Render and store a batch of pending PDFs. Returns how many were tried."""
    ids = await _lease_pending_pdfs(db)
    if not ids:
        return 0
    files = FileService(db, get_settings())
    documents: list[tuple[uuid.UUID, str]] = []
    for certificate_id in ids:
        row = await db.get(EventCertificate, certificate_id, populate_existing=True)
        facts = facts_for(row) if row is not None else None
        try:
            if facts is None:
                raise ValueError("Pending certificates must use schema 2")
            documents.append((certificate_id, await certificate_html(db, files, facts)))
        except Exception as error:  # noqa: BLE001 - retried with backoff
            await _record_render_failure(db, certificate_id, error)
    # Release the read transaction before launching Chromium.
    await db.rollback()
    results = await render_certificate_pdfs([html for _, html in documents])
    for (certificate_id, _), result in zip(documents, results, strict=True):
        if isinstance(result, BaseException):
            await _record_render_failure(db, certificate_id, result)
            continue
        try:
            row = await save_certificate_pdf(db, certificate_id, result)
            if row is not None:
                await _publish(db, row)
            await db.commit()
        except Exception as error:  # noqa: BLE001 - retried with backoff
            await _record_render_failure(db, certificate_id, error)
    return len(ids)


async def complete_finished_requests(db: AsyncSession) -> None:
    """Mark ISSUING requests ISSUED once every recipient's PDF is stored."""
    requests = list(
        await db.scalars(
            select(EventCertificateRequest)
            .where(
                EventCertificateRequest.decision == "APPROVED",
                EventCertificateRequest.generation_status == "ISSUING",
                ~_outstanding(EventCertificateRequest.id).exists(),
                ~_pending_pdfs(EventCertificateRequest.id).exists(),
            )
            .with_for_update(skip_locked=True)
            .limit(20)
        )
    )
    now = datetime.now(UTC)
    for request in requests:
        request.generation_status = "ISSUED"
        request.issued_at = now
        await audit_certificate_request(db, request, "issued", None)
    await db.commit()


async def reconcile_certificates(db: AsyncSession) -> None:
    # Signing commits one certificate per transaction, so a worker restart
    # resumes after any committed certificate. Rendering never holds a lock.
    for _ in range(PDF_BATCH):
        if not await generate_next_event_certificate(db):
            break
    for _ in range(PDF_BATCH):
        if not await generate_next_badge_certificate(db):
            break
    await render_pending_certificate_pdfs(db)
    await complete_finished_requests(db)
