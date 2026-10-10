import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FocusArea(Base):
    __tablename__ = "focus_areas"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_focus_areas_name"),
        CheckConstraint(
            "description IS NULL OR length(description) <= 1500",
            name="ck_focus_areas_description",
        ),
        CheckConstraint("code ~ '^[A-Z][A-Z0-9_]*$'", name="ck_focus_areas_code"),
        UniqueConstraint("code", name="uq_focus_areas_code"),
        Index("uq_focus_areas_name_lower", text("lower(btrim(name))"), unique=True),
    )
