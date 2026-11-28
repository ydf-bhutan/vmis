import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class FeedbackFormVersion(Base):
    __tablename__ = "feedback_form_versions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    version: Mapped[int] = mapped_column(Integer, unique=True)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    published_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    questions: Mapped[list["FeedbackQuestion"]] = relationship(
        cascade="all, delete-orphan",
        order_by="FeedbackQuestion.position",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint("version > 0", name="ck_feedback_form_versions_positive"),
        CheckConstraint(
            "status IN ('DRAFT','PUBLISHED','ARCHIVED')",
            name="ck_feedback_form_versions_status",
        ),
        CheckConstraint(
            "(status = 'PUBLISHED' AND published_at IS NOT NULL) OR status <> 'PUBLISHED'",
            name="ck_feedback_form_versions_published_at",
        ),
        Index(
            "uq_feedback_form_versions_published",
            "status",
            unique=True,
            postgresql_where=status == "PUBLISHED",
        ),
        Index(
            "uq_feedback_form_versions_draft",
            "status",
            unique=True,
            postgresql_where=status == "DRAFT",
        ),
    )


class FeedbackQuestion(Base):
    __tablename__ = "feedback_questions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    form_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("feedback_form_versions.id", ondelete="CASCADE")
    )
    question_key: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4)
    question_type: Mapped[str] = mapped_column(String(20))
    prompt: Mapped[str] = mapped_column(Text)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    position: Mapped[int] = mapped_column(Integer)
    text_limit: Mapped[int | None] = mapped_column(Integer)
    metric_key: Mapped[str | None] = mapped_column(String(30))
    config: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "id", "form_version_id", name="uq_feedback_questions_id_version"
        ),
        UniqueConstraint(
            "form_version_id", "question_key", name="uq_feedback_questions_version_key"
        ),
        UniqueConstraint(
            "form_version_id", "position", name="uq_feedback_questions_position"
        ),
        CheckConstraint(
            "question_type IN ('RATING','TEXT','LINEAR_SCALE','MULTIPLE_CHOICE','CHECKBOX','SHORT_ANSWER','PARAGRAPH')",
            name="ck_feedback_questions_type",
        ),
        CheckConstraint(
            "length(btrim(prompt)) BETWEEN 1 AND 500",
            name="ck_feedback_questions_prompt",
        ),
        CheckConstraint("position > 0", name="ck_feedback_questions_position"),
        CheckConstraint(
            "(question_type IN ('TEXT','SHORT_ANSWER','PARAGRAPH') AND text_limit BETWEEN 1 AND 5000 AND metric_key IS NULL) "
            "OR (question_type = 'RATING' AND text_limit IS NULL) "
            "OR (question_type IN ('LINEAR_SCALE','MULTIPLE_CHOICE','CHECKBOX') AND text_limit IS NULL AND metric_key IS NULL)",
            name="ck_feedback_questions_configuration",
        ),
        CheckConstraint(
            "metric_key IS NULL OR metric_key IN ('OVERALL','USABILITY','FEATURES','PERFORMANCE','USEFULNESS')",
            name="ck_feedback_questions_metric",
        ),
        Index("ix_feedback_questions_key", "question_key"),
    )


class FeedbackSubmission(Base):
    __tablename__ = "feedback_submissions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    form_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("feedback_form_versions.id", ondelete="RESTRICT"), index=True
    )
    role_code: Mapped[str] = mapped_column(String(40))
    request_id: Mapped[uuid.UUID] = mapped_column()
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship(lazy="selectin")
    form_version: Mapped[FeedbackFormVersion] = relationship(lazy="selectin")
    answers: Mapped[list["FeedbackAnswer"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
        lazy="selectin",
        foreign_keys="FeedbackAnswer.submission_id",
    )

    __table_args__ = (
        UniqueConstraint(
            "id", "form_version_id", name="uq_feedback_submissions_id_version"
        ),
        UniqueConstraint(
            "user_id", "request_id", name="uq_feedback_submissions_request"
        ),
        CheckConstraint(
            "role_code IN ('AUTHENTICATED_USER','VOLUNTEER','CLUSTER_COORDINATOR','DZONGKHAG_COORDINATOR')",
            name="ck_feedback_submissions_role",
        ),
        Index("ix_feedback_submissions_submitted", "submitted_at", "id"),
        Index(
            "ix_feedback_submissions_user_submitted", "user_id", "submitted_at", "id"
        ),
        Index("ix_feedback_submissions_role_submitted", "role_code", "submitted_at"),
    )


class FeedbackAnswer(Base):
    __tablename__ = "feedback_answers"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column()
    question_id: Mapped[uuid.UUID] = mapped_column(index=True)
    form_version_id: Mapped[uuid.UUID] = mapped_column()
    rating_value: Mapped[int | None] = mapped_column(Integer)
    text_value: Mapped[str | None] = mapped_column(Text)
    selected_options: Mapped[list[str] | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    question: Mapped[FeedbackQuestion] = relationship(
        lazy="selectin", foreign_keys=[question_id]
    )
    submission: Mapped[FeedbackSubmission] = relationship(
        back_populates="answers", lazy="selectin", foreign_keys=[submission_id]
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["submission_id", "form_version_id"],
            ["feedback_submissions.id", "feedback_submissions.form_version_id"],
            name="fk_feedback_answer_submission_version",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["question_id", "form_version_id"],
            ["feedback_questions.id", "feedback_questions.form_version_id"],
            name="fk_feedback_answer_question_version",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "submission_id", "question_id", name="uq_feedback_answers_question"
        ),
        CheckConstraint(
            "(rating_value IS NOT NULL AND rating_value BETWEEN 0 AND 10 AND text_value IS NULL AND selected_options IS NULL) OR "
            "(rating_value IS NULL AND text_value IS NOT NULL AND length(btrim(text_value)) > 0 AND selected_options IS NULL) OR "
            "(rating_value IS NULL AND text_value IS NULL AND selected_options IS NOT NULL)",
            name="ck_feedback_answers_value",
        ),
    )
