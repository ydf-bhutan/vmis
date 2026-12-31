import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CertificateLayoutElement(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    type: Literal["dynamic_text", "static_text", "image"]
    field: (
        Literal[
            "participant_name",
            "volunteer_cid",
            "event_name",
            "event_date",
            "event_type",
            "certificate_number",
            "organization_name",
            "signer_name",
            "signer_title",
            "issue_date",
        ]
        | None
    ) = None
    text: str | None = Field(default=None, max_length=500)
    file_id: uuid.UUID | None = None
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)
    font_family: Literal["SERIF", "SANS", "CLASSIC"] = "SERIF"
    font_size: int = Field(default=28, ge=8, le=120)
    font_weight: Literal["normal", "bold"] = "normal"
    color: str = Field(default="#29231F", pattern=r"^#[0-9A-Fa-f]{6}$")
    alignment: Literal["left", "center", "right"] = "center"
    rotation: int = Field(default=0, ge=-180, le=180)
    z_index: int = Field(default=0, ge=0, le=100)

    @model_validator(mode="after")
    def validate_content(self):
        if self.type == "dynamic_text" and self.field is None:
            raise ValueError("Dynamic text must use an allowed certificate field")
        if self.type == "static_text" and not (self.text or "").strip():
            raise ValueError("Static text elements cannot be empty")
        if self.type == "image" and self.file_id is None:
            raise ValueError("Image elements must reference a private uploaded file")
        if self.type != "image" and self.file_id is not None:
            raise ValueError("Only image elements can reference uploaded files")
        return self


class CertificateVisualLayout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    orientation: Literal["LANDSCAPE", "PORTRAIT"]
    canvas_width: Literal[842] = 842
    canvas_height: Literal[595, 1191] = 595
    elements: list[CertificateLayoutElement] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def validate_page_orientation(self):
        expected = 595 if self.orientation == "LANDSCAPE" else 1191
        if self.canvas_height != expected:
            raise ValueError("Canvas dimensions must match the selected A4 orientation")
        if len({element.id for element in self.elements}) != len(self.elements):
            raise ValueError("Layout element IDs must be unique")
        if any(
            element.x + element.width > 1.001 or element.y + element.height > 1.001
            for element in self.elements
        ):
            raise ValueError("Layout elements must fit within the certificate page")
        return self


class EventCertificateRead(BaseModel):
    certificate_number: str
    volunteer_name: str
    volunteer_cid: str | None = None
    volunteer_hours: Decimal = Decimal(0)
    event_id: uuid.UUID | None = None
    event_title: str = ""
    event_type_name: str = ""
    event_start_at: datetime | None = None
    event_end_at: datetime | None = None
    badge_name: str | None = None
    timezone_name: str
    issued_at: datetime
    template_name: str = "VMIS participation"
    brand_label: str = "VMIS · VOLUNTEER PARTICIPATION"
    certificate_title: str = "Certificate of Participation"
    intro_text: str = "This certifies that"
    participation_text: str = "participated in"
    accent_color: str = "#F58220"
    orientation: Literal["LANDSCAPE", "PORTRAIT"] = "LANDSCAPE"
    organization_name: str | None = None
    organization_logo_data: str | None = None
    background_svg: str | None = None
    html_template: str | None = Field(default=None, exclude=True)
    document_template_data: str | None = Field(default=None, exclude=True)
    document_template_format: Literal["DOCX"] | None = None
    text_color: str = "#29231F"
    font_family: Literal["SERIF", "SANS", "CLASSIC"] = "SERIF"
    signature_blocks: list[dict[str, str]] = Field(default_factory=list)
    show_event_type: bool = True
    show_event_date: bool = True
    show_certificate_number: bool = True
    layout_json: CertificateVisualLayout | None = None
    preview_html: str = ""
    verification_url: str | None = None


class CertificateSignatoryInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=80)
    title: str = Field(default="", max_length=80)
    # A private PNG/JPEG uploaded for this template; optional.
    file_id: uuid.UUID | None = None


class EventCertificateTemplateInput(BaseModel):
    """The few choices an administrator makes; layout and branding are fixed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: Literal["EVENT", "BADGE"]
    template_name: str = Field(min_length=2, max_length=120)
    design: Literal["CLASSIC", "MODERN", "FRETWORK"]
    title: str = Field(min_length=3, max_length=60)
    statement: str = Field(min_length=3, max_length=200)
    show_event_date: bool = True
    show_event_type: bool = True
    show_hours: bool = True
    signatories: list[CertificateSignatoryInput] = Field(
        default_factory=list, max_length=2
    )

    @field_validator("title", "statement", "template_name")
    @classmethod
    def single_line(cls, value: str) -> str:
        text = " ".join(value.split())
        if not text:
            raise ValueError("Enter some text")
        if "{{" in text or "}}" in text:
            raise ValueError(
                "Remove {{ }} placeholders. The volunteer's name, the event and "
                "the details are added to the certificate automatically."
            )
        return text

    @model_validator(mode="after")
    def distinct_images(self):
        images = [item.file_id for item in self.signatories if item.file_id]
        if len(images) != len(set(images)):
            raise ValueError("Use a different signature image for each signatory")
        return self


class CertificateSignatoryRead(BaseModel):
    name: str
    title: str = ""
    file_id: uuid.UUID | None = None


class EventCertificateTemplateRead(BaseModel):
    """A template version summary. Legacy versions are listed read-only."""

    id: uuid.UUID
    version: int
    kind: Literal["EVENT", "BADGE"]
    template_name: str
    design: Literal["CLASSIC", "MODERN", "FRETWORK"] | None
    title: str
    statement: str
    show_event_date: bool
    show_event_type: bool
    show_hours: bool
    signatories: list[CertificateSignatoryRead]
    is_legacy: bool
    is_active: bool
    is_in_use: bool = False
    created_at: datetime


class CertificatePreviewRead(BaseModel):
    html: str


class CertificateSignatoryPublic(BaseModel):
    name: str
    title: str = ""


class CertificateSummaryRead(BaseModel):
    certificate_code: str
    kind: Literal["EVENT", "BADGE"]
    recipient_name: str
    title: str
    event_title: str | None = None
    badge_name: str | None = None
    event_start: datetime | None = None
    event_end: datetime | None = None
    timezone_name: str = "Asia/Thimphu"
    verified_hours: Decimal | None = None
    issuer: str
    signatories: list[CertificateSignatoryPublic] = Field(default_factory=list)
    issued_at: datetime


class MyCertificateRead(CertificateSummaryRead):
    verification_url: str


class OwnedCertificateRead(BaseModel):
    id: uuid.UUID
    certificate_code: str
    kind: Literal["EVENT", "BADGE"]
    title: str
    event_title: str | None
    badge_name: str | None
    issued_at: datetime


class PublicCertificateVerificationRead(CertificateSummaryRead):
    status: Literal["VALID", "REVOKED", "INVALID"]
    signature_valid: bool
    revoked_at: datetime | None = None
    pdf_sha256: str | None = None
    signature_algorithm: str
    key_fingerprint: str
    checked_at: datetime


class IssuedCertificateRead(CertificateSummaryRead):
    id: uuid.UUID
    status: Literal["ISSUED", "REVOKED"]
    revoked_at: datetime | None = None
    pdf_ready: bool


class CertificateRevocationInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str = Field(min_length=3, max_length=2000)


class CertificateCidCheckInput(BaseModel):
    cid: str = Field(min_length=7, max_length=20, pattern=r"^[0-9]+$")


class CertificateCidCheckRead(BaseModel):
    matches: bool
