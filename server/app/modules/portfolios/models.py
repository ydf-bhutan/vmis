import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class ProfileSetupDraft(IdentityTimestamps, Base):
    __tablename__ = "profile_setup_drafts"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    step: Mapped[str] = mapped_column(
        String(20), default="personal", server_default="personal"
    )
    data: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    organization_request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organization_registration_requests.id", ondelete="RESTRICT")
    )
    organization_logo_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), index=True
    )
    supporting_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    consent_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), index=True
    )
    __table_args__ = (
        CheckConstraint("version > 0", name="ck_profile_setup_draft_version"),
        CheckConstraint(
            "NOT (COALESCE(data->'organization', '{}'::jsonb) ?| ARRAY['country','countryCode','dzongkhag','gewog','chiwog'])",
            name="ck_profile_setup_draft_no_org_geography",
        ),
        CheckConstraint(
            "COALESCE(data->'organization'->>'mode', '') = 'request' OR NOT (COALESCE(data->'organization', '{}'::jsonb) ? 'requestLocation')",
            name="ck_profile_setup_draft_request_location",
        ),
        CheckConstraint(
            "step IN ('personal','organization','consent','review')",
            name="ck_profile_setup_draft_step",
        ),
        CheckConstraint(
            "jsonb_typeof(data) = 'object' AND octet_length(data::text) <= 131072",
            name="ck_profile_setup_draft_data",
        ),
    )
