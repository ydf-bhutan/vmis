"""Certificate requests and who is eligible."""

import hashlib
import uuid
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateRecipient,
    EventCertificateRequest,
    EventRegistration,
)
from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories import events as events_repo
from app.modules.events.schemas.certificate_requests import (
    CertificateRequestRead,
    CertificateRequestStatus,
    CertificateReviewRead,
    EventCertificateRequestsRead,
)
from app.modules.events.services.attendance_finalization import (
    flag_missing_checkouts_for_review as _flag_missing_checkouts_for_review,
)
from app.modules.events.services.event_policies import get_submission_policy
from app.modules.events.services.event_status import event_status as _event_status
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.service_hours.models import ServiceHourRecord
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import undeleted_user_exists
from app.shared import PaginationParams
from app.shared.responses import paginate_mappings, status_counts

Recipient = EventCertificateRecipient


Request = EventCertificateRequest


def completed(event: Event) -> bool:
    return (
        event.published_at is not None
        and event.cancelled_at is None
        and _event_status(event, 0) in {"COMPLETED", "ARCHIVED"}
    )


async def _event(db: AsyncSession, event_id: uuid.UUID) -> Event:
    event = await events_repo.get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    return event


async def require_request_scope(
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
        if await access_repo.co_managed_event_ids(db, actor_id, [event.id]):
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


def eligibility(event_id: uuid.UUID):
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
    rows = await db.execute(eligibility(event.id).order_by(EventRegistration.id))
    return [(registration_id, hours) for registration_id, hours in rows]


def version(scope_id: uuid.UUID, candidates: list[tuple[uuid.UUID, Decimal]]) -> str:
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


async def request_summary(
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


async def event_certificate_requests(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventCertificateRequestsRead:
    event = await _event(db, event_id)
    permissions = await require_request_scope(db, event, actor_id)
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
    can_request = completed(event) and (not history or history[0].status == "REJECTED")
    eligible_count = 0
    direct_version = None
    if can_request and "certificates.issue_events" in permissions:
        candidates = await _candidates(db, event)
        eligible_count = len(candidates)
        if candidates:
            direct_version = version(event.id, candidates)
    elif can_request:
        await _flag_missing_checkouts_for_review(db, event)
        eligible_count = (
            await db.scalar(
                select(func.count()).select_from(eligibility(event_id).subquery())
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


def _queue_status():
    return func.coalesce(Request.generation_status, Request.decision)


async def review_queue_counts(db: AsyncSession) -> dict[str, int]:
    return await status_counts(
        db,
        _summary_statement(),
        _queue_status(),
        ("PENDING", "FAILED", "ISSUED", "REJECTED"),
    )


async def review_queue(
    db: AsyncSession,
    pagination: PaginationParams,
    status: CertificateRequestStatus | None,
):
    query = _summary_statement()
    if status is not None:
        query = query.where(_queue_status() == status)
    rows, meta = await paginate_mappings(db, query, pagination)
    return [_summary(row) for row in rows], meta


async def review_details(
    db: AsyncSession, request_id: uuid.UUID
) -> CertificateReviewRead:
    event_id = await db.scalar(select(Request.event_id).where(Request.id == request_id))
    if event_id is None:
        raise HTTPException(404, "Certificate request not found")
    event = await _event(db, event_id)
    summary = await request_summary(db, request_id)
    candidates = (
        await _candidates(db, event)
        if summary.status == "PENDING" and completed(event)
        else None
    )
    legacy_count = await _legacy_certificate_count(db, event_id)
    await db.commit()
    return CertificateReviewRead(
        **summary.model_dump(),
        eligible_recipient_count=len(candidates) if candidates is not None else None,
        recipient_version=version(request_id, candidates)
        if candidates is not None
        else None,
        legacy_certificate_count=legacy_count,
    )
