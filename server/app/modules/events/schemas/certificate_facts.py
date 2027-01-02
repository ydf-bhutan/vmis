"""What a certificate says."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CertificateKind = Literal["EVENT", "BADGE"]


CertificateDesign = Literal["CLASSIC", "MODERN", "FRETWORK"]


ISSUER = "Bhutan Youth Development Fund · Young Volunteers In Action"


INTRO = "This certifies that"


class CertificateSignatory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    title: str = Field(default="", max_length=80)
    # Private file holding the signature image, if any, and its SHA-256.
    file_id: str | None = None
    sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class CertificateDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_date: bool = True
    hours: bool = True
    event_type: bool = True


class CertificateFacts(BaseModel):
    """The signed content of a schema 2 certificate. No images or markup."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[2] = 2
    certificate_code: str
    kind: CertificateKind
    recipient_name: str
    title: str
    intro: str = INTRO
    statement: str
    event_title: str | None = None
    badge_name: str | None = None
    event_type_name: str | None = None
    event_start: datetime | None = None
    event_end: datetime | None = None
    timezone_name: str = "Asia/Thimphu"
    verified_hours: Decimal
    issued_at: datetime
    issuer: str = ISSUER
    signatories: list[CertificateSignatory] = Field(default_factory=list, max_length=2)
    details: CertificateDetails = Field(default_factory=CertificateDetails)
    design: CertificateDesign = "CLASSIC"
    template_version_id: str | None = None
    asset_digests: dict[str, str] = Field(default_factory=dict)

    @property
    def subject(self) -> str:
        return (self.badge_name if self.kind == "BADGE" else self.event_title) or ""
