import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, Integer, String, Text
from sqlalchemy import func as sql_func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)


class VolunteerTerm(Base):
    __tablename__ = "volunteer_terms"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    description: Mapped[str | None] = mapped_column(Text)
    duration_years: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=sql_func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=sql_func.now(), onupdate=sql_func.now()
    )

    __table_args__ = (
        CheckConstraint(
            f"description IS NULL OR length(description) <= {CATALOG_DESCRIPTION_MAX_LENGTH}",
            name="ck_volunteer_terms_description",
        ),
        CheckConstraint(
            "duration_years BETWEEN 1 AND 100",
            name="ck_volunteer_terms_duration_years",
        ),
        Index("uq_volunteer_terms_name_lower", sql_func.lower(name), unique=True),
    )
