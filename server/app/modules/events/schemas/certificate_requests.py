import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

CertificateRequestStatus = Literal["PENDING", "REJECTED", "ISSUING", "ISSUED", "FAILED"]
Reason = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=3, max_length=2000, pattern=r"^[^\x00]*$"
    ),
]
RecipientVersion = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class CertificateRequestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rationale: Reason


class CertificateApprovalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient_version: RecipientVersion


class DirectCertificateIssuanceInput(CertificateApprovalInput):
    rationale: Reason


class CertificateRejectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Reason


class CertificateRequestRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    event_title: str
    event_type: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    timezone_name: str
    requester_name: str
    requested_at: datetime
    rationale: str
    issued_directly: bool = False
    requested_recipient_count: int
    status: CertificateRequestStatus
    decided_at: datetime | None
    reviewer_name: str | None
    rejection_reason: str | None
    approved_recipient_count: int | None
    issued_recipient_count: int | None
    issued_at: datetime | None


class CertificateReviewRead(CertificateRequestRead):
    eligible_recipient_count: int | None
    recipient_version: str | None
    legacy_certificate_count: int


class EventCertificateRequestsRead(BaseModel):
    history: list[CertificateRequestRead]
    eligible_recipient_count: int
    legacy_certificate_count: int
    can_request: bool
    direct_issue_recipient_version: RecipientVersion | None = None
