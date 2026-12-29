"""Event certificate requests, review and the immutable approved recipient set."""

import hashlib
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.audit.capture import capture
from app.modules.event_types.models.event_type import EventType
from app.modules.events import repositories as repo
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateRecipient,
    EventCertificateRequest,
    EventRegistration,
)
from app.modules.events.schemas.certificate_requests import (
    CertificateRequestRead,
    CertificateRequestStatus,
    CertificateReviewRead,
    EventCertificateRequestsRead,
)
from app.modules.events.services.events import (
    _event_status,
    _flag_missing_checkouts_for_review,
    get_submission_policy,
)
from app.modules.notifications.schemas import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.onboarding.models import WorkflowEvent
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.service_hours.models import ServiceHourRecord
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import undeleted_user_exists
from app.shared import PaginationParams
from app.shared.responses import paginate_mappings

Request = EventCertificateRequest
Recipient = EventCertificateRecipient


def _completed(event: Event) -> bool:
    return (
        event.published_at is not None
        and event.cancelled_at is None
        and _event_status(event, 0) in {"COMPLETED", "ARCHIVED"}
    )


async def _event(db: AsyncSession, event_id: uuid.UUID) -> Event:
    event = await repo.get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    return event


async def _require_request_scope(
    db: AsyncSession, event: Event, actor_id: uuid.UUID
) -> set[str]:
    permissions = await get_user_permission_codes(db, actor_id)
    if "events.update" not in permissions:
        raise HTTPException(403, "You do not have permission to request certificates")
    if (
        "events.manage_all" in permissions
        and event.published_at is not None
        and event.status != "DRAFT"
    ):
        return permissions
    if event.created_by_user_id != actor_id:
        if await repo.co_managed_event_ids(db, actor_id, [event.id]):
            return permissions
    else:
        policy = await get_submission_policy(db, actor_id)
        organizations = {link.organization_id for link in event.organization_links}
        dzongkhags = {link.dzongkhag_id for link in event.dzongkhag_links}
        if organizations.intersection(item.id for item in policy.organizations) or (
            dzongkhags.intersection(item.id for item in policy.dzongkhags)
        ):
            return permissions
    raise HTTPException(404, "Event not found")


def _eligibility(event_id: uuid.UUID):
    return (
        select(EventRegistration.id, ServiceHourRecord.hours)
        .join(
            ServiceHourRecord, ServiceHourRecord.registration_id == EventRegistration.id
        )
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_status == "PRESENT",
            EventRegistration.attendance_review_required.is_(False),
            ServiceHourRecord.status == "VERIFIED",
            undeleted_user_exists(EventRegistration.volunteer_user_id),
            ~select(EventCertificate.id)
            .where(EventCertificate.registration_id == EventRegistration.id)
            .exists(),
        )
    )


async def _candidates(
    db: AsyncSession, event: Event
) -> list[tuple[uuid.UUID, Decimal]]:
    await _flag_missing_checkouts_for_review(db, event)
    rows = await db.execute(_eligibility(event.id).order_by(EventRegistration.id))
    return [(registration_id, hours) for registration_id, hours in rows]


def _version(scope_id: uuid.UUID, candidates: list[tuple[uuid.UUID, Decimal]]) -> str:
    digest = hashlib.sha256(scope_id.bytes)
    for registration_id, hours in candidates:
        digest.update(f"{registration_id}:{hours:.2f}\n".encode("ascii"))
    return digest.hexdigest()


def _summary_statement():
    requester = aliased(User)
    requester_profile = aliased(UserProfile)
    reviewer = aliased(User)
    reviewer_profile = aliased(UserProfile)
    recipient_count = (
        select(func.count())
        .select_from(Recipient)
        .where(Recipient.request_id == Request.id)
        .scalar_subquery()
    )
    issued_count = (
        select(func.count())
        .select_from(Recipient)
        .join(
            EventCertificate,
            EventCertificate.registration_id == Recipient.registration_id,
        )
        .where(Recipient.request_id == Request.id)
        .scalar_subquery()
    )
    return (
        select(
            Request,
            Event.title.label("event_title"),
            EventType.name.label("event_type"),
            Event.start_at.label("event_start_at"),
            Event.end_at.label("event_end_at"),
            Event.timezone_name,
            func.coalesce(
                func.nullif(requester_profile.full_name, ""),
                func.nullif(
                    func.trim(
                        func.concat_ws(
                            " ",
                            requester_profile.first_name,
                            requester_profile.last_name,
                        )
                    ),
                    "",
                ),
                requester.username,
            ).label("requester_name"),
            func.coalesce(
                func.nullif(reviewer_profile.full_name, ""),
                func.nullif(
                    func.trim(
                        func.concat_ws(
                            " ", reviewer_profile.first_name, reviewer_profile.last_name
                        )
                    ),
                    "",
                ),
                reviewer.username,
            ).label("reviewer_name"),
            recipient_count.label("approved_recipient_count"),
            issued_count.label("issued_recipient_count"),
        )
        .join(Event, Event.id == Request.event_id)
        .join(EventType, EventType.id == Event.event_type_id)
        .join(requester, requester.id == Request.requested_by_user_id)
        .outerjoin(requester_profile, requester_profile.user_id == requester.id)
        .outerjoin(reviewer, reviewer.id == Request.decided_by_user_id)
        .outerjoin(reviewer_profile, reviewer_profile.user_id == reviewer.id)
        .order_by(Request.requested_at.desc(), Request.id.desc())
    )


def _summary(row) -> CertificateRequestRead:
    request = row[Request]
    return CertificateRequestRead.model_validate(
        {
            **dict(row),
            "id": request.id,
            "event_id": request.event_id,
            "requested_at": request.requested_at,
            "rationale": request.rationale,
            "issued_directly": request.issued_directly,
            "requested_recipient_count": request.requested_recipient_count,
            "status": request.generation_status or request.decision,
            "decided_at": request.decided_at,
            "rejection_reason": request.rejection_reason,
            "issued_at": request.issued_at,
            "approved_recipient_count": (
                row.approved_recipient_count if request.decision == "APPROVED" else None
            ),
            "issued_recipient_count": (
                row.issued_recipient_count if request.decision == "APPROVED" else None
            ),
        }
    )


async def _request_summary(
    db: AsyncSession, request_id: uuid.UUID
) -> CertificateRequestRead:
    row = (
        (await db.execute(_summary_statement().where(Request.id == request_id)))
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise HTTPException(404, "Certificate request not found")
    return _summary(row)


async def _legacy_certificate_count(db: AsyncSession, event_id: uuid.UUID) -> int:
    return (
        await db.scalar(
            select(func.count())
            .select_from(EventCertificate)
            .where(
                EventCertificate.event_id == event_id,
                ~select(Recipient.request_id)
                .where(Recipient.registration_id == EventCertificate.registration_id)
                .exists(),
            )
        )
        or 0
    )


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


async def event_certificate_requests(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventCertificateRequestsRead:
    event = await _event(db, event_id)
    permissions = await _require_request_scope(db, event, actor_id)
    rows = (
        (
            await db.execute(
                _summary_statement().where(Request.event_id == event_id).limit(20)
            )
        )
        .mappings()
        .all()
    )
    history = [_summary(row) for row in rows]
    can_request = _completed(event) and (not history or history[0].status == "REJECTED")
    eligible_count = 0
    direct_version = None
    if can_request and "certificates.issue_events" in permissions:
        candidates = await _candidates(db, event)
        eligible_count = len(candidates)
        if candidates:
            direct_version = _version(event.id, candidates)
    elif can_request:
        await _flag_missing_checkouts_for_review(db, event)
        eligible_count = (
            await db.scalar(
                select(func.count()).select_from(_eligibility(event_id).subquery())
            )
            or 0
        )
    legacy_count = await _legacy_certificate_count(db, event_id)
    await db.commit()
    return EventCertificateRequestsRead(
        history=history,
        can_request=can_request and eligible_count > 0,
        eligible_recipient_count=eligible_count,
        legacy_certificate_count=legacy_count,
        direct_issue_recipient_version=direct_version,
    )


async def submit_certificate_request(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    rationale: str,
) -> CertificateRequestRead:
    event = await _event(db, event_id)
    await _require_request_scope(db, event, actor_id)
    if not _completed(event):
        raise HTTPException(
            409, "Certificates can only be requested for a completed event"
        )
    existing_id = await db.scalar(
        select(Request.id).where(
            Request.event_id == event_id, Request.decision != "REJECTED"
        )
    )
    if existing_id is not None:
        return await _request_summary(db, existing_id)
    await _flag_missing_checkouts_for_review(db, event)
    count = await db.scalar(
        select(func.count()).select_from(_eligibility(event_id).subquery())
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
    return await _request_summary(db, request.id)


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
    permissions = await _require_request_scope(db, event, actor_id)
    if "certificates.issue_events" not in permissions:
        raise HTTPException(
            403, "You do not have permission to issue certificates directly"
        )
    if not _completed(event):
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
            return await _request_summary(db, existing.id)
        if existing.decision == "PENDING":
            raise HTTPException(
                409, "This event already has a pending certificate request"
            )
        raise HTTPException(
            409, "Certificates have already been authorized for this event"
        )

    candidates = await _candidates(db, event)
    if recipient_version != _version(event_id, candidates):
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
    return await _request_summary(db, request.id)


async def review_queue(
    db: AsyncSession,
    pagination: PaginationParams,
    status: CertificateRequestStatus | None,
):
    query = _summary_statement()
    if status is not None:
        query = query.where(
            func.coalesce(Request.generation_status, Request.decision) == status
        )
    rows, meta = await paginate_mappings(db, query, pagination)
    return [_summary(row) for row in rows], meta


async def review_details(
    db: AsyncSession, request_id: uuid.UUID
) -> CertificateReviewRead:
    event_id = await db.scalar(select(Request.event_id).where(Request.id == request_id))
    if event_id is None:
        raise HTTPException(404, "Certificate request not found")
    event = await _event(db, event_id)
    summary = await _request_summary(db, request_id)
    candidates = (
        await _candidates(db, event)
        if summary.status == "PENDING" and _completed(event)
        else None
    )
    legacy_count = await _legacy_certificate_count(db, event_id)
    await db.commit()
    return CertificateReviewRead(
        **summary.model_dump(),
        eligible_recipient_count=len(candidates) if candidates is not None else None,
        recipient_version=_version(request_id, candidates)
        if candidates is not None
        else None,
        legacy_certificate_count=legacy_count,
    )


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
        return await _request_summary(db, request_id)
    if request.decision != "PENDING":
        raise HTTPException(409, "This request has already been decided")
    candidates: list[tuple[uuid.UUID, Decimal]] = []
    if recipient_version is not None:
        if actor_id == request.requested_by_user_id:
            raise HTTPException(403, "A different reviewer must approve this request")
        if not _completed(event):
            raise HTTPException(
                409, "The event is no longer completed and open for certificate review"
            )
        candidates = await _candidates(db, event)
        if recipient_version != _version(request_id, candidates):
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
    return await _request_summary(db, request_id)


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
    return await _request_summary(db, request_id)
