import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class NamedLookupMixin:
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(150))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Country(NamedLookupMixin, Base):
    __tablename__ = "countries"


class Organization(NamedLookupMixin, Base):
    __tablename__ = "organizations"


class Dzongkhag(NamedLookupMixin, Base):
    __tablename__ = "dzongkhags"


class Gewog(NamedLookupMixin, Base):
    __tablename__ = "gewogs"

    dzongkhag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("dzongkhags.id", ondelete="RESTRICT"), index=True
    )


class Village(NamedLookupMixin, Base):
    __tablename__ = "villages"

    gewog_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("gewogs.id", ondelete="RESTRICT"), index=True
    )
