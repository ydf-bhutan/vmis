import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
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
