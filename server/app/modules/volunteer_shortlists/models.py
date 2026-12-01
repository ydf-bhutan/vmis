import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class VolunteerShortlist(Base):
    __tablename__ = "volunteer_shortlists"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(150))
    kind: Mapped[str] = mapped_column(
        String(20), default="volunteer", server_default="volunteer"
    )
    purpose: Mapped[str] = mapped_column(String(2000), default="", server_default="")
    status: Mapped[str] = mapped_column(
        String(20), default="ACTIVE", server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        CheckConstraint(
            "kind IN ('volunteer', 'coordinator')", name="ck_shortlist_kind"
        ),
        CheckConstraint(
            "length(btrim(name)) BETWEEN 1 AND 150", name="ck_volunteer_shortlist_name"
        ),
        CheckConstraint(
            "status IN ('ACTIVE','ARCHIVED')", name="ck_volunteer_shortlist_status"
        ),
        CheckConstraint("version > 0", name="ck_volunteer_shortlist_version"),
        Index("ix_volunteer_shortlists_owner_status", "owner_user_id", "status"),
    )


class VolunteerShortlistMember(Base):
    __tablename__ = "volunteer_shortlist_members"
    shortlist_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("volunteer_shortlists.id", ondelete="RESTRICT"), primary_key=True
    )
    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ShortlistSelectionRun(Base):
    __tablename__ = "shortlist_selection_runs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    shortlist_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("volunteer_shortlists.id", ondelete="CASCADE")
    )
    method: Mapped[str] = mapped_column(String(8))
    algorithm: Mapped[str] = mapped_column(String(32))
    capacity: Mapped[int | None]
    waitlist_capacity: Mapped[int | None]
    eligible_count: Mapped[int]
    selected_count: Mapped[int]
    criteria: Mapped[dict] = mapped_column(JSONB)
    criteria_labels: Mapped[dict] = mapped_column(JSONB)
    ranking: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    preferences: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    pool_digest: Mapped[str] = mapped_column(String(64))
    resolution_digest: Mapped[str | None] = mapped_column(String(64))
    seed: Mapped[str | None] = mapped_column(String(64))
    shortlist_name: Mapped[str] = mapped_column(String(150))
    rationale: Mapped[str] = mapped_column(Text)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    @property
    def preference_labels(self) -> dict[str, str]:
        return {
            key: self.criteria_labels[key]
            for key in ("preferred_location", "event_threshold")
            if key in self.criteria_labels
        }

    __table_args__ = (
        CheckConstraint(
            "(method = 'all' AND seed IS NULL AND capacity IS NULL "
            "AND selected_count = eligible_count) OR "
            "(method = 'draw' AND seed IS NOT NULL AND capacity > 0 "
            "AND capacity IS NOT NULL AND selected_count = least(capacity, eligible_count)) OR "
            "(method = 'ranked' AND seed IS NULL AND capacity > 0 "
            "AND capacity IS NOT NULL AND selected_count = least(capacity, eligible_count))",
            name="ck_shortlist_selection_method",
        ),
        CheckConstraint("eligible_count > 0", name="ck_shortlist_selection_pool"),
        CheckConstraint(
            "waitlist_capacity IS NULL OR (method = 'ranked' AND waitlist_capacity BETWEEN 0 AND 5000)",
            name="ck_shortlist_selection_waitlist_capacity",
        ),
        Index("ix_shortlist_selection_latest", "shortlist_id", "applied_at", "id"),
    )


class ShortlistSelectionResult(Base):
    __tablename__ = "shortlist_selection_results"
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("shortlist_selection_runs.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(primary_key=True)
    # Historical identifier. Account deletion must not be blocked by a report.
    volunteer_user_id: Mapped[uuid.UUID]
    evidence: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    __table_args__ = (
        UniqueConstraint(
            "run_id", "volunteer_user_id", name="uq_shortlist_selection_result"
        ),
        CheckConstraint("position > 0", name="ck_shortlist_selection_position"),
    )
