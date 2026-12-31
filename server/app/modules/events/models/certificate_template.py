import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class EventCertificateTemplateVersion(IdentityTimestamps, Base):
    __tablename__ = "event_certificate_template_versions"

    version: Mapped[int] = mapped_column(Integer, nullable=False)
    template_name: Mapped[str] = mapped_column(String(120), nullable=False)
    brand_label: Mapped[str] = mapped_column(String(120), nullable=False)
    certificate_title: Mapped[str] = mapped_column(String(160), nullable=False)
    intro_text: Mapped[str] = mapped_column(String(240), nullable=False)
    participation_text: Mapped[str] = mapped_column(Text, nullable=False)
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False)
    orientation: Mapped[str] = mapped_column(
        String(12), nullable=False, default="LANDSCAPE", server_default="LANDSCAPE"
    )
    organization_name: Mapped[str | None] = mapped_column(String(160))
    organization_logo_data: Mapped[str | None] = mapped_column(Text)
    background_svg: Mapped[str | None] = mapped_column(Text)
    html_template: Mapped[str | None] = mapped_column(Text)
    document_template_data: Mapped[str | None] = mapped_column(Text)
    document_template_format: Mapped[str | None] = mapped_column(String(8))
    text_color: Mapped[str] = mapped_column(
        String(7), nullable=False, default="#29231F", server_default="#29231F"
    )
    font_family: Mapped[str] = mapped_column(
        String(30), nullable=False, default="SERIF", server_default="SERIF"
    )
    signature_blocks: Mapped[list[dict]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    layout_json: Mapped[dict | None] = mapped_column(JSONB)
    show_event_type: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    show_event_date: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    show_certificate_number: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    # Schema 2 templates use a fixed design and only the simple text fields;
    # schema 1 rows are legacy designs kept so issued certificates still render.
    schema_version: Mapped[int] = mapped_column(
        Integer, default=2, server_default="1", nullable=False
    )
    kind: Mapped[str] = mapped_column(
        String(10), default="EVENT", server_default="EVENT", nullable=False
    )
    design: Mapped[str | None] = mapped_column(String(20))
    show_hours: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assets: Mapped[list["EventCertificateTemplateAsset"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("version", name="uq_event_certificate_template_version"),
        CheckConstraint("version > 0", name="ck_event_certificate_template_version"),
        CheckConstraint(
            "kind IN ('EVENT', 'BADGE')", name="ck_event_certificate_template_kind"
        ),
        CheckConstraint(
            "(schema_version = 1 AND design IS NULL) OR "
            "(schema_version = 2 AND design IN ('CLASSIC', 'MODERN', 'FRETWORK'))",
            name="ck_event_certificate_template_design",
        ),
        CheckConstraint(
            "schema_version = 2 OR NOT is_active",
            name="ck_event_certificate_template_active_schema",
        ),
        Index(
            "uq_event_certificate_template_active_kind",
            "kind",
            unique=True,
            postgresql_where=text("is_active = true"),
            sqlite_where=text("is_active = 1"),
        ),
    )


class EventCertificateTemplateAsset(Base):
    __tablename__ = "event_certificate_template_assets"

    template_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_certificate_template_versions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
