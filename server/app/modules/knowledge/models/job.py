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
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class KnowledgeJob(Base):
    """Durable background work. Celery carries only its ID and lease."""

    __tablename__ = "knowledge_jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(20))
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_documents.id", ondelete="CASCADE")
    )
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("knowledge_versions.id", ondelete="CASCADE")
    )
    status: Mapped[str] = mapped_column(
        String(20), default="PENDING", server_default="PENDING"
    )
    # Raised by every new request, so work asked for during a run is not lost.
    generation: Mapped[int] = mapped_column(
        Integer, default=1, server_default=text("1")
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    lease_token: Mapped[uuid.UUID | None] = mapped_column()
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_error: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("kind IN ('PROCESS','INDEX')", name="ck_knowledge_jobs_kind"),
        CheckConstraint(
            "(kind = 'PROCESS') = (version_id IS NOT NULL)",
            name="ck_knowledge_jobs_target",
        ),
        CheckConstraint(
            "status IN ('PENDING','RUNNING','DONE','FAILED')",
            name="ck_knowledge_jobs_status",
        ),
        CheckConstraint(
            "(lease_token IS NULL) = (lease_until IS NULL)",
            name="ck_knowledge_jobs_lease",
        ),
        Index(
            "uq_knowledge_jobs_process",
            "version_id",
            unique=True,
            postgresql_where=text("kind = 'PROCESS'"),
        ),
        Index(
            "uq_knowledge_jobs_index",
            "document_id",
            unique=True,
            postgresql_where=text("kind = 'INDEX'"),
        ),
        Index(
            "ix_knowledge_jobs_due",
            "next_attempt_at",
            postgresql_where=text("status IN ('PENDING','RUNNING')"),
        ),
    )
