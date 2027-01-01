import uuid
from datetime import datetime

from sqlalchemy import (
    REAL,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class KnowledgeGuide(Base):
    """What an administrator changed about a guide that comes with VMIS.

    A guide nobody changed has no row. Its text, page and permissions are in the code.
    """

    __tablename__ = "knowledge_guides"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    guide_id: Mapped[str] = mapped_column(String(80), unique=True)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    # False when only switched off, or restored: then the text from VMIS counts.
    is_edited: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    # The version in the code that this text replaced.
    base_version: Mapped[int] = mapped_column(Integer)
    # Grows with every change, so an answer built on older text is recognised.
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class KnowledgeGuideVector(Base):
    """The meaning of one guide text. The key covers the text and the model."""

    __tablename__ = "knowledge_guide_vectors"

    text_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    embedding: Mapped[list[float]] = mapped_column(ARRAY(REAL))
