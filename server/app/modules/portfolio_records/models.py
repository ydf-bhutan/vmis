import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps, ReviewFields


class PortfolioReviewPolicy(Base):
    __tablename__ = "portfolio_review_policies"
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    verification_required: Mapped[bool] = mapped_column(
        default=True, server_default=text("true")
    )
    review_destination: Mapped[str] = mapped_column(
        String(32), default="COORDINATOR", server_default="COORDINATOR"
    )
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    __table_args__ = (
        CheckConstraint(
            "kind IN ('SKILL','ACHIEVEMENT')", name="ck_portfolio_policy_kind"
        ),
        CheckConstraint(
            "review_destination IN ('COORDINATOR','ORGANIZATION_COORDINATOR','AREA_COORDINATOR','ADMIN')",
            name="ck_portfolio_policy_destination",
        ),
        CheckConstraint("version > 0", name="ck_portfolio_policy_version"),
    )


class AchievementCategory(IdentityTimestamps, Base):
    __tablename__ = "achievement_categories"
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(1000))
    entry_limit: Mapped[int] = mapped_column(default=3, server_default="3")
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    __table_args__ = (
        Index(
            "uq_achievement_category_name", func.lower(func.btrim(name)), unique=True
        ),
        CheckConstraint(
            "length(btrim(name)) BETWEEN 1 AND 100", name="ck_achievement_category_name"
        ),
        CheckConstraint(
            "entry_limit BETWEEN 1 AND 20", name="ck_achievement_category_limit"
        ),
    )


class PortfolioRecord(IdentityTimestamps, ReviewFields, Base):
    __tablename__ = "portfolio_records"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    request_id: Mapped[uuid.UUID]
    kind: Mapped[str] = mapped_column(
        String(20), ForeignKey("portfolio_review_policies.kind", ondelete="RESTRICT")
    )
    verification_required: Mapped[bool] = mapped_column(
        default=True, server_default=text("true")
    )
    review_destination: Mapped[str] = mapped_column(
        String(32), default="COORDINATOR", server_default="COORDINATOR"
    )
    policy_version: Mapped[int] = mapped_column(default=1, server_default="1")
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("skills.id", ondelete="RESTRICT"), index=True
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("achievement_categories.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    issuer: Mapped[str | None] = mapped_column(String(200))
    achieved_on: Mapped[date | None] = mapped_column(Date)
    document_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(24), default="PENDING", server_default="PENDING"
    )
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    review_comment_html: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (
        UniqueConstraint("user_id", "request_id", name="uq_portfolio_record_request"),
        Index("ix_portfolio_record_queue", "status", "submitted_at", "id"),
        Index(
            "uq_portfolio_record_skill",
            "user_id",
            "skill_id",
            unique=True,
            postgresql_where=text(
                "kind = 'SKILL' AND status IN ('PENDING','REVISION_REQUIRED','APPROVED','PUBLISHED')"
            ),
        ),
        CheckConstraint(
            "(kind = 'SKILL' AND skill_id IS NOT NULL AND category_id IS NULL) OR (kind = 'ACHIEVEMENT' AND skill_id IS NULL AND category_id IS NOT NULL)",
            name="ck_portfolio_record_kind",
        ),
        CheckConstraint(
            "status IN ('PENDING','REVISION_REQUIRED','APPROVED','PUBLISHED','REJECTED','WITHDRAWN')",
            name="ck_portfolio_record_status",
        ),
        CheckConstraint("version > 0", name="ck_portfolio_record_version"),
        CheckConstraint(
            "policy_version > 0", name="ck_portfolio_record_policy_version"
        ),
        CheckConstraint(
            "review_destination IN ('COORDINATOR','ORGANIZATION_COORDINATOR','AREA_COORDINATOR','ADMIN')",
            name="ck_portfolio_record_destination",
        ),
        CheckConstraint(
            "(status <> 'PUBLISHED' OR NOT verification_required) AND (status NOT IN ('PENDING','REVISION_REQUIRED','APPROVED','REJECTED') OR verification_required)",
            name="ck_portfolio_record_verification",
        ),
        CheckConstraint(
            "length(btrim(title)) BETWEEN 1 AND 255", name="ck_portfolio_record_title"
        ),
        CheckConstraint(
            "description IS NULL OR length(description) <= 2000",
            name="ck_portfolio_record_description",
        ),
    )


class PortfolioRecordAction(IdentityTimestamps, Base):
    __tablename__ = "portfolio_record_actions"
    record_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("portfolio_records.id", ondelete="RESTRICT"), index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(String(30))
    comment: Mapped[str | None] = mapped_column(String(2000))
    comment_html: Mapped[str | None] = mapped_column(Text)
    document_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    snapshot: Mapped[dict] = mapped_column(JSONB)
