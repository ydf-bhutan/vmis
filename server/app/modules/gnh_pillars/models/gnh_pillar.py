import uuid

from sqlalchemy import CheckConstraint, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class GnhPillar(Base):
    __tablename__ = "gnh_pillars"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))

    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_gnh_pillars_name"),
        CheckConstraint(
            "description IS NULL OR length(description) <= 1500",
            name="ck_gnh_pillars_description",
        ),
        CheckConstraint("code ~ '^[A-Z][A-Z0-9_]*$'", name="ck_gnh_pillars_code"),
        UniqueConstraint("code", name="uq_gnh_pillars_code"),
        Index("uq_gnh_pillars_name_lower", text("lower(btrim(name))"), unique=True),
    )
