import uuid
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class CoordinatorApplicationDraft(IdentityTimestamps, Base):
    __tablename__ = "coordinator_application_drafts"
    applicant_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(20))
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    step: Mapped[str] = mapped_column(
        String(20), default="details", server_default="details"
    )
    request_organization: Mapped[bool] = mapped_column(
        default=False, server_default="false"
    )
    data: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )
    organization_request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organization_registration_requests.id", ondelete="RESTRICT")
    )
    organization_supporting_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    organization_logo_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), index=True
    )
    supporting_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    psea_certificate_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    __table_args__ = (
        UniqueConstraint(
            "applicant_user_id", "kind", name="uq_coordinator_draft_owner_kind"
        ),
        CheckConstraint(
            "kind IN ('cluster','dzongkhag')", name="ck_coordinator_draft_kind"
        ),
        CheckConstraint("version > 0", name="ck_coordinator_draft_version"),
        CheckConstraint(
            "step IN ('details','scope','application','review')",
            name="ck_coordinator_draft_step",
        ),
        CheckConstraint(
            "jsonb_typeof(data) = 'object' AND octet_length(data::text) <= 131072",
            name="ck_coordinator_draft_data",
        ),
    )
