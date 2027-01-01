import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    REAL,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class KnowledgeVersion(Base):
    """One uploaded file, article text or corrected text. Its source never changes."""

    __tablename__ = "knowledge_versions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_documents.id", ondelete="CASCADE")
    )
    number: Mapped[int] = mapped_column(Integer)
    file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), unique=True
    )
    source_text: Mapped[str | None] = mapped_column(Text)
    # Set for text corrected by a person: the version that holds the file it came from.
    original_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "knowledge_versions.id",
            name="fk_knowledge_versions_original",
            ondelete="CASCADE",
        ),
        index=True,
    )
    checksum_sha256: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(
        String(20), default="PROCESSING", server_default="PROCESSING"
    )
    error_code: Mapped[str | None] = mapped_column(String(50))
    # [{"code": "SCANNED_PAGES", "pages": [1, 2]}], shown before publishing.
    warnings: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    page_count: Mapped[int | None] = mapped_column(Integer)
    # The reading rules that produced the sections, so older ones can be redone.
    reader_version: Mapped[int | None] = mapped_column(Integer)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("document_id", "number", name="uq_knowledge_version_number"),
        CheckConstraint(
            "(file_id IS NULL) <> (source_text IS NULL)",
            name="ck_knowledge_versions_source",
        ),
        CheckConstraint(
            "original_version_id IS NULL OR source_text IS NOT NULL",
            name="ck_knowledge_versions_correction",
        ),
        CheckConstraint(
            "status IN ('PROCESSING','READY','FAILED')",
            name="ck_knowledge_versions_status",
        ),
        CheckConstraint(
            "(status = 'FAILED') = (error_code IS NOT NULL)",
            name="ck_knowledge_versions_error",
        ),
    )


class KnowledgeSection(Base):
    """The text under one heading. Vimo answers from whole sections."""

    __tablename__ = "knowledge_sections"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_versions.id", ondelete="CASCADE")
    )
    position: Mapped[int] = mapped_column(Integer)
    # Headings from the outermost to this section's own, without the title.
    headings: Mapped[list[str]] = mapped_column(ARRAY(Text))
    content: Mapped[str] = mapped_column(Text)
    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)

    __table_args__ = (
        UniqueConstraint("version_id", "position", name="uq_knowledge_section"),
    )


class KnowledgeChunk(Base):
    """A searchable piece of a section, starting with its title and headings."""

    __tablename__ = "knowledge_chunks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    section_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_sections.id", ondelete="CASCADE"), index=True
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_versions.id", ondelete="CASCADE")
    )
    position: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    search: Mapped[Any] = mapped_column(
        TSVECTOR, Computed("to_tsvector('english'::regconfig, content)", persisted=True)
    )
    # Number of searchable words, which BM25 needs to compare long and short chunks.
    word_count: Mapped[int] = mapped_column(Integer)
    # Kept here so the Qdrant index can be rebuilt without embedding again.
    embedding: Mapped[list[float] | None] = mapped_column(ARRAY(REAL))
    embedding_model: Mapped[str | None] = mapped_column(String(100))

    __table_args__ = (
        UniqueConstraint("version_id", "position", name="uq_knowledge_chunk"),
        CheckConstraint(
            "(embedding IS NULL) = (embedding_model IS NULL)",
            name="ck_knowledge_chunks_embedding",
        ),
        Index("ix_knowledge_chunks_search", "search", postgresql_using="gin"),
    )
