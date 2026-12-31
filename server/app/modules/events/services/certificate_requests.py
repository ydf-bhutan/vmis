"""Event certificate requests, review and the immutable approved recipient set."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateRecipient,
    EventCertificateRequest,
)
from app.modules.events.schemas.certificate_requests import CertificateRequestRead
from app.modules.events.services.attendance_finalization import (
    flag_missing_checkouts_for_review as _flag_missing_checkouts_for_review,
)
from app.modules.events.services.certificate_request_views import (
    _candidates,
    _event,
    completed,
    eligibility,
    request_summary,
    require_request_scope,
    version,
)
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.onboarding.models import WorkflowEvent

Recipient = EventCertificateRecipient


Request = EventCertificateRequest


async def audit_certificate_request(
    db: AsyncSession,
    request: Request,
    action: str,
    actor_id: uuid.UUID | None,
    **changes,
) -> None:
    await capture(
        db,
        actor_user_id=actor_id,
        action=action,
        system_name="VMIS certificate issuance worker" if actor_id is None else None,
        outcome="failed" if action == "issuance_failed" else "succeeded",
        reason_code="CERTIFICATE_ISSUANCE_FAILED"
        if action == "issuance_failed"
        else None,
        entity_type="event_certificate_request",
        entity_id=request.id,
        changes={"event_id": str(request.event_id), **changes},
    )


async def submit_certificate_request(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    rationale: str,
) -> CertificateRequestRead:
    event = await _event(db, event_id)
    await require_request_scope(db, event, actor_id)
    if not completed(event):
        raise HTTPException(
            409, "Certificates can only be requested for a completed event"
        )
    existing_id = await db.scalar(
        select(Request.id).where(
            Request.event_id == event_id, Request.decision != "REJECTED"
        )
    )
    if existing_id is not None:
        return await request_summary(db, existing_id)
    await _flag_missing_checkouts_for_review(db, event)
    count = await db.scalar(
        select(func.count()).select_from(eligibility(event_id).subquery())
    )
    if not count:
        raise HTTPException(
            409, "This event has no eligible recipients awaiting certificates"
        )
    request = Request(
        event_id=event_id,
        requested_by_user_id=actor_id,
        requested_at=datetime.now(UTC),
        rationale=rationale,
        requested_recipient_count=count,
    )
    db.add(request)
    await db.flush()
    await audit_certificate_request(
        db, request, "request", actor_id, recipient_count=count
    )
    db.add(
        WorkflowEvent(
            topic="certificate_request.REVIEW_REQUIRED",
            payload={"entity_id": str(request.id)},
        )
    )
    await db.commit()
    return await request_summary(db, request.id)


def _snapshot_recipients(
    db: AsyncSession, request: Request, candidates: list[tuple[uuid.UUID, Decimal]]
) -> None:
    db.add_all(
        Recipient(
            request_id=request.id,
            event_id=request.event_id,
            registration_id=registration_id,
            verified_hours=hours,
        )
        for registration_id, hours in candidates
    )


async def issue_event_certificates_directly(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    rationale: str,
    recipient_version: str,
) -> CertificateRequestRead:
    event = await _event(db, event_id)
    permissions = await require_request_scope(db, event, actor_id)
    if "certificates.issue_events" not in permissions:
        raise HTTPException(
            403, "You do not have permission to issue certificates directly"
        )
    if not completed(event):
        raise HTTPException(
            409, "Certificates can only be issued for a completed event"
        )

    existing = await db.scalar(
        select(Request).where(
            Request.event_id == event_id, Request.decision != "REJECTED"
        )
    )
    if existing is not None:
        if existing.issued_directly:
            return await request_summary(db, existing.id)
        if existing.decision == "PENDING":
            raise HTTPException(
                409, "This event already has a pending certificate request"
            )
        raise HTTPException(
            409, "Certificates have already been authorized for this event"
        )

    candidates = await _candidates(db, event)
    if recipient_version != version(event_id, candidates):
        raise HTTPException(
            409, "Eligible recipients changed. Reload the event before issuing."
        )
    if not candidates:
        raise HTTPException(
            409, "This event has no eligible recipients awaiting certificates"
        )

    now = datetime.now(UTC)
    request = Request(
        event_id=event_id,
        requested_by_user_id=actor_id,
        requested_at=now,
        rationale=rationale,
        requested_recipient_count=len(candidates),
        decision="APPROVED",
        issued_directly=True,
        decided_by_user_id=actor_id,
        decided_at=now,
        generation_status="ISSUING",
    )
    db.add(request)
    await db.flush()
    _snapshot_recipients(db, request, candidates)
    await audit_certificate_request(
        db, request, "direct_issue", actor_id, recipient_count=len(candidates)
    )
    await db.commit()
    return await request_summary(db, request.id)


async def _lock_review(
    db: AsyncSession, request_id: uuid.UUID
) -> tuple[Event, Request]:
    event_id = await db.scalar(select(Request.event_id).where(Request.id == request_id))
    if event_id is None:
        raise HTTPException(404, "Certificate request not found")
    event = await _event(db, event_id)
    request = await db.get(Request, request_id, with_for_update=True)
    assert request is not None
    return event, request


async def decide_certificate_request(
    db: AsyncSession,
    request_id: uuid.UUID,
    actor_id: uuid.UUID,
    *,
    recipient_version: str | None = None,
    rejection_reason: str | None = None,
) -> CertificateRequestRead:
    event, request = await _lock_review(db, request_id)
    decision = "APPROVED" if recipient_version is not None else "REJECTED"
    if request.decision == decision:
        return await request_summary(db, request_id)
    if request.decision != "PENDING":
        raise HTTPException(409, "This request has already been decided")
    candidates: list[tuple[uuid.UUID, Decimal]] = []
    if recipient_version is not None:
        if actor_id == request.requested_by_user_id:
            raise HTTPException(403, "A different reviewer must approve this request")
        if not completed(event):
            raise HTTPException(
                409, "The event is no longer completed and open for certificate review"
            )
        candidates = await _candidates(db, event)
        if recipient_version != version(request_id, candidates):
            raise HTTPException(
                409, "Eligible recipients changed. Reload the request before approving."
            )
        if not candidates:
            raise HTTPException(
                409, "This event has no eligible recipients awaiting certificates"
            )
        _snapshot_recipients(db, request, candidates)
        request.generation_status = "ISSUING"
    request.decision = decision
    request.decided_by_user_id = actor_id
    request.decided_at = datetime.now(UTC)
    request.rejection_reason = rejection_reason
    label = decision.lower()
    body = f'Your certificate request for "{event.title}" was {label}.'
    if rejection_reason:
        body += f" Reason: {rejection_reason}"
    else:
        body += " Certificate issuance has started."
    await audit_certificate_request(
        db, request, label, actor_id, recipient_count=len(candidates)
    )
    await mark_review_handled(db, "certificate_request", request.id)
    await NotificationService(db).send(
        NotificationSend(
            type=f"EVENT_CERTIFICATES_{decision}",
            category="EVENT",
            title=f"Event certificate request {label}",
            body=body,
            channels=["IN_APP"] if decision == "APPROVED" else ["IN_APP", "EMAIL"],
            recipient_ids=[request.requested_by_user_id],
            action_path=f"/dashboard/events/{event.id}",
            idempotency_key=f"event-certificates:{request.id}:{label}",
        )
    )
    await db.commit()
    return await request_summary(db, request_id)


async def retry_approved_issuance(
    db: AsyncSession, request_id: uuid.UUID, actor_id: uuid.UUID
) -> CertificateRequestRead:
    _, request = await _lock_review(db, request_id)
    if request.decision != "APPROVED":
        raise HTTPException(
            409, "Approve the certificate request before retrying issuance"
        )
    if request.generation_status == "FAILED":
        request.generation_status = "ISSUING"
        # Make this request's certificates whose PDF failed to render due again.
        await db.execute(
            update(EventCertificate)
            .where(
                EventCertificate.status == "ISSUED",
                EventCertificate.pdf_status == "PENDING",
                EventCertificate.registration_id.in_(
                    select(Recipient.registration_id).where(
                        Recipient.request_id == request.id
                    )
                ),
            )
            .values(pdf_attempts=0, pdf_retry_at=datetime.now(UTC))
            .execution_options(synchronize_session=False)
        )
        await audit_certificate_request(db, request, "retry", actor_id)
        await db.commit()
    return await request_summary(db, request_id)
