import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.qualifications.models.qualification import Qualification
from app.modules.volunteer_terms.models.volunteer_term import VolunteerTerm
from app.shared.workflow_models import IdentityTimestamps


class UserPortfolio(IdentityTimestamps, Base):
    __tablename__ = "user_portfolios"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    qualification_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("qualifications.id", ondelete="RESTRICT"), index=True
    )
    volunteer_term_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("volunteer_terms.id", ondelete="RESTRICT"), index=True
    )
    profile_skill_records: Mapped[list[PortfolioRecord]] = relationship(
        primaryjoin="and_(UserPortfolio.user_id == foreign(PortfolioRecord.user_id), PortfolioRecord.kind == 'SKILL', PortfolioRecord.status.in_(['APPROVED', 'PUBLISHED']))",
        viewonly=True,
        lazy="selectin",
    )

    @property
    def skills(self) -> list[str]:
        return sorted(
            record.title for record in self.__dict__.get("profile_skill_records", [])
        )

    interests: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default="[]"
    )
    education_details: Mapped[str | None] = mapped_column(Text)
    motivation: Mapped[str | None] = mapped_column(Text)
    term: Mapped[VolunteerTerm | None] = relationship(lazy="selectin")
    qualification_record: Mapped[Qualification | None] = relationship(lazy="selectin")

    @property
    def volunteer_term(self) -> str | None:
        term = self.__dict__.get("term")
        return term.name if term else None

    @property
    def qualification(self) -> str | None:
        qualification = self.__dict__.get("qualification_record")
        return qualification.name if qualification else None

    __table_args__ = (
        CheckConstraint(
            "jsonb_typeof(interests) = 'array' AND jsonb_array_length(interests) <= 50",
            name="ck_portfolio_interests",
        ),
        CheckConstraint(
            "motivation IS NULL OR length(motivation) <= 2000",
            name="ck_portfolio_motivation",
        ),
        CheckConstraint(
            "education_details IS NULL OR length(education_details) <= 2000",
            name="ck_portfolio_education",
        ),
    )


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
