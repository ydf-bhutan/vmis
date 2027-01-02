import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(30))
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(
        String(20), default="DRAFT", server_default="DRAFT"
    )
    access_all: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    review_date: Mapped[date | None] = mapped_column(Date)
    # Vimo reads this version. It stays set while archived, so restoring is exact.
    published_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "knowledge_versions.id",
            name="fk_knowledge_documents_published_version",
            ondelete="SET NULL",
            use_alter=True,
        )
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    roles: Mapped[list["KnowledgeDocumentRole"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )

    __table_args__ = (
        CheckConstraint(
            "category IN ('ABOUT','POLICIES','PROCEDURES','PROGRAMMES','OTHER')",
            name="ck_knowledge_documents_category",
        ),
        CheckConstraint(
            "kind IN ('FILE','ARTICLE')", name="ck_knowledge_documents_kind"
        ),
        CheckConstraint(
            "status IN ('DRAFT','PUBLISHED','ARCHIVED')",
            name="ck_knowledge_documents_status",
        ),
        Index(
            "ix_knowledge_documents_status_updated",
            "status",
            "updated_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )


class KnowledgeDocumentRole(Base):
    """A role that may get answers from a restricted document."""

    __tablename__ = "knowledge_document_roles"

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"), primary_key=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), primary_key=True
    )
