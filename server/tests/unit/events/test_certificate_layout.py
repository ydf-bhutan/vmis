"""Legacy (schema 1) certificate layouts still validate and render."""

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.modules.events.schemas.certificate import (
    CertificateLayoutElement,
    CertificateVisualLayout,
    EventCertificateRead,
)
from app.modules.events.services.certificate_rendering import render_certificate_html


def _element(**changes) -> dict:
    return {
        "id": "participant-name",
        "type": "dynamic_text",
        "field": "participant_name",
        "x": 0.1,
        "y": 0.2,
        "width": 0.8,
        "height": 0.1,
        **changes,
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"field": "arbitrary_field"},
        {"x": -0.01},
        {"width": 1.1},
        {"rotation": 181},
        {"font_size": 121},
        {"color": "red"},
        {"onClick": "javascript:alert(1)"},
    ],
)
def test_layout_element_rejects_untrusted_or_out_of_bounds_values(changes):
    with pytest.raises(ValidationError):
        CertificateLayoutElement(**_element(**changes))


def test_layout_enforces_a4_dimensions_and_prevents_overflow_and_duplicate_ids():
    with pytest.raises(ValidationError, match="dimensions"):
        CertificateVisualLayout(
            orientation="PORTRAIT",
            canvas_height=595,
            elements=[_element()],
        )
    with pytest.raises(ValidationError, match="fit within"):
        CertificateVisualLayout(
            orientation="LANDSCAPE",
            elements=[_element(x=0.5, width=0.6)],
        )
    with pytest.raises(ValidationError, match="unique"):
        CertificateVisualLayout(
            orientation="LANDSCAPE",
            elements=[_element(), _element()],
        )


@pytest.mark.parametrize(
    ("orientation", "page_size"),
    [("LANDSCAPE", "A4 landscape"), ("PORTRAIT", "A4 portrait")],
)
def test_canonical_renderer_uses_backend_data_cid_fallback_and_a4_orientation(
    orientation, page_size
):
    layout = CertificateVisualLayout(
        orientation=orientation,
        canvas_height=595 if orientation == "LANDSCAPE" else 1191,
        elements=[
            _element(),
            _element(
                id="cid",
                type="static_text",
                field=None,
                text="CID: volunteer_cid <script>",
                x=0.1,
                y=0.4,
                width=0.8,
                height=0.1,
            ),
        ],
    )
    certificate = EventCertificateRead(
        certificate_number="VMIS-2026-000001",
        volunteer_name="Backend Volunteer",
        volunteer_cid=None,
        event_id=uuid.uuid4(),
        event_title="Backend Event",
        event_type_name="Community service",
        event_start_at=datetime(2026, 11, 2, 9, tzinfo=UTC),
        event_end_at=None,
        timezone_name="Asia/Thimphu",
        issued_at=datetime(2026, 11, 2, 10, tzinfo=UTC),
        orientation=orientation,
        layout_json=layout,
    )

    document = render_certificate_html(certificate)

    assert f"@page {{ size:A4 {page_size.removeprefix('A4 ')}" in document
    assert "Backend Volunteer" in document
    assert (
        "Backend Event" not in document
    )  # The layout uses the participant field only.
    assert "CID unavailable" in document
    assert "&lt;script&gt;" in document
    assert "<script>" not in document


def test_dynamic_long_name_is_scaled_to_its_assigned_box():
    long_name = "A very long volunteer name " * 8
    layout = CertificateVisualLayout(
        orientation="LANDSCAPE",
        elements=[_element(width=0.4, font_size=36)],
    )
    certificate = EventCertificateRead(
        certificate_number="VMIS-2026-000001",
        volunteer_name=long_name,
        event_id=uuid.uuid4(),
        event_title="Event",
        event_type_name="Type",
        event_start_at=None,
        event_end_at=None,
        timezone_name="UTC",
        issued_at=datetime(2026, 11, 2, tzinfo=UTC),
        layout_json=layout,
    )

    document = render_certificate_html(certificate)

    assert "font-size:0.9501cqw" in document
    assert long_name in document
