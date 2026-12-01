"""Pending review records for the guarded Playwright database."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import CoordinatorApplication
from app.modules.files.constants import FileStatus, ScanStatus
from app.modules.files.models import File
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.volunteers.models import VolunteerConsent


async def seed_reviews(
    db: AsyncSession,
    actors: dict[str, UUID],
    organization_id: UUID,
    skill_id: UUID,
    now: datetime,
) -> None:
    def evidence(owner: UUID, purpose: str, label: str) -> UUID:
        identifier = uuid4()
        db.add(
            File(
                id=identifier,
                bucket="browser-fixtures",
                object_key=f"evidence/{identifier}",
                original_filename=f"{label}.pdf",
                mime_type="application/pdf",
                detected_mime_type="application/pdf",
                size_bytes=128,
                status=FileStatus.READY,
                scan_status=ScanStatus.CLEAN,
                purpose=purpose,
                uploaded_by_user_id=owner,
                is_temporary=False,
                verified_at=now,
            )
        )
        return identifier

    consent = evidence(actors["minor"], "GUARDIAN_CONSENT", "consent")
    supporting = evidence(actors["candidate"], "COORDINATOR_DOCUMENT", "application")
    training = evidence(actors["candidate"], "COORDINATOR_DOCUMENT", "training")
    skill = evidence(actors["profile"], "PORTFOLIO_EVIDENCE", "first-aid")
    await db.flush()
    db.add_all(
        [
            VolunteerConsent(
                volunteer_user_id=actors["minor"],
                guardian_name="Synthetic Guardian",
                guardian_relationship="Parent",
                guardian_phone="+97517123456",
                document_file_id=consent,
                status="PENDING",
            ),
            CoordinatorApplication(
                applicant_user_id=actors["candidate"],
                application_type="ORGANIZATION",
                organization_id=organization_id,
                reason="Help organize community volunteering.",
                supporting_file_id=supporting,
                psea_certificate_file_id=training,
                status="PENDING",
            ),
            PortfolioRecord(
                user_id=actors["profile"],
                request_id=uuid4(),
                kind="SKILL",
                skill_id=skill_id,
                title="E2E first aid",
                document_file_id=skill,
                status="PENDING",
                review_destination="ADMIN",
            ),
        ]
    )
