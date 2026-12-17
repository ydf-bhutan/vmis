import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.users.models.enums import UserStatus

if TYPE_CHECKING:
    from app.modules.roles.models.user_role import UserRole
    from app.modules.users.models.user_profile import UserProfile


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), index=True)
    username: Mapped[str] = mapped_column(String(100), index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    auth_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    authenticator: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    appearance: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    status: Mapped[UserStatus] = mapped_column(
        Enum(UserStatus, name="user_status"), default=UserStatus.ACTIVE
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_last_failed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    password_cooldown_level: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    password_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True
    )
    deleted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    deletion_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    profile: Mapped["UserProfile"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    volunteer_enrolled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="UserRole.user_id",
    )

    __table_args__ = (
        CheckConstraint("auth_version >= 0", name="ck_users_auth_version"),
        CheckConstraint("failed_login_attempts >= 0", name="ck_users_failed_attempts"),
        CheckConstraint(
            "deleted_at IS NULL OR status = 'DEACTIVATED'",
            name="ck_users_deleted_status",
        ),
        CheckConstraint(
            "(deleted_at IS NULL AND deleted_by_user_id IS NULL AND deletion_reason IS NULL) OR (deleted_at IS NOT NULL AND deleted_by_user_id IS NOT NULL AND deletion_reason IS NOT NULL AND length(btrim(deletion_reason)) BETWEEN 3 AND 1000)",
            name="ck_users_deletion_metadata",
        ),
        Index(
            "ix_users_volunteer_enrollment",
            id,
            postgresql_where=volunteer_enrolled_at.is_not(None),
        ),
        Index(
            "uq_users_email_lower",
            func.lower(email),
            unique=True,
            postgresql_where=deleted_at.is_(None),
        ),
        Index(
            "uq_users_username_lower",
            func.lower(username),
            unique=True,
            postgresql_where=deleted_at.is_(None),
        ),
    )
