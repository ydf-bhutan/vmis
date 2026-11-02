"""Shared columns and database invariants for official and proposed profiles."""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column


class OrganizationDetails:
    year_of_establishment: Mapped[int | None] = mapped_column(Integer)
    acronym: Mapped[str | None] = mapped_column(String(50))
    website_url: Mapped[str | None] = mapped_column(String(2048))
    vision: Mapped[str | None] = mapped_column(Text)
    mission: Mapped[str | None] = mapped_column(Text)
    registration_status: Mapped[str | None] = mapped_column(String(20))
    registration_exemption_reason: Mapped[str | None] = mapped_column(String(1000))
    registration_certificate_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )


def detail_constraints(prefix: str) -> tuple[CheckConstraint | Index, ...]:
    return (
        Index(
            f"ix_{prefix}_registration_certificate", "registration_certificate_file_id"
        ),
        CheckConstraint(
            "year_of_establishment BETWEEN 1000 AND 9999",
            name=f"ck_{prefix}_establishment_year",
        ),
        CheckConstraint(
            "acronym IS NULL OR length(btrim(acronym)) > 0", name=f"ck_{prefix}_acronym"
        ),
        CheckConstraint(
            "website_url IS NULL OR website_url ~* '^https?://[^[:space:]]+$'",
            name=f"ck_{prefix}_website",
        ),
        CheckConstraint(
            "vision IS NULL OR length(btrim(vision)) BETWEEN 1 AND 10000",
            name=f"ck_{prefix}_vision",
        ),
        CheckConstraint(
            "mission IS NULL OR length(btrim(mission)) BETWEEN 1 AND 10000",
            name=f"ck_{prefix}_mission",
        ),
        CheckConstraint(
            "registration_status IS NULL OR registration_status IN ('REGISTERED','NOT_REGISTERED','EXEMPT')",
            name=f"ck_{prefix}_registration_status",
        ),
        CheckConstraint(
            "COALESCE((registration_status = 'REGISTERED' AND registration_certificate_file_id IS NOT NULL AND registration_exemption_reason IS NULL) OR "
            "(registration_status = 'EXEMPT' AND registration_certificate_file_id IS NULL AND registration_number IS NULL AND registration_exemption_reason IS NOT NULL AND length(btrim(registration_exemption_reason)) > 0) OR "
            "(registration_status = 'NOT_REGISTERED' AND registration_certificate_file_id IS NULL AND registration_number IS NULL AND registration_exemption_reason IS NULL) OR "
            "(registration_status IS NULL AND registration_certificate_file_id IS NULL AND registration_exemption_reason IS NULL), false)",
            name=f"ck_{prefix}_registration_evidence",
        ),
    )
