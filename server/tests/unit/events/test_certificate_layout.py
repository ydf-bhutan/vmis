"""Certificate layout validation and canonical rendering tests."""

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.modules.events.models import EventCertificateTemplateVersion
from app.modules.events.schemas.event import (
    CertificateLayoutElement,
    CertificateVisualLayout,
    EventCertificateRead,
    EventCertificateTemplateInput,
)
from app.modules.events.services.certificate_rendering import render_certificate_html
from app.modules.events.services.events import _sample_certificate_template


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


def _template_input(**changes) -> EventCertificateTemplateInput:
    values = {
        "template_name": "Test certificate",
        "brand_label": "VMIS",
        "certificate_title": "Certificate of Participation",
        "intro_text": "This certifies that",
        "participation_text": "Bearing CID No. volunteer_cid",
        "accent_color": "#C2410C",
        "orientation": "LANDSCAPE",
        "text_color": "#29231F",
        "font_family": "SERIF",
        "signature_blocks": [{"image_data": "", "name": "Signer", "title": "Director"}],
    }
    values.update(changes)
    return EventCertificateTemplateInput(**values)


def test_active_template_sample_uses_saved_visual_design_without_volunteer_data():
    template = EventCertificateTemplateVersion(
        version=1,
        is_active=True,
        **_template_input(
            template_name="Active event design",
            certificate_title="Certificate of Volunteerism",
            participation_text="Bearing CID No. {{volunteer_cid}}",
            show_event_date=False,
            signature_blocks=[
                {
                    "image_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7Z1LsAAAAASUVORK5CYII=",
                    "name": "Signer",
                    "title": "Director",
                }
            ],
        ).model_dump(mode="json"),
    )
    sample = _sample_certificate_template(template)

    assert sample.template_name == "Active event design"
    assert sample.certificate_title == "Certificate of Volunteerism"
    assert sample.event_title == "Event name"
    assert sample.volunteer_name == "Volunteer name"
    assert sample.show_event_date is False
    rendered = render_certificate_html(sample)
    assert "Certificate of Volunteerism" in rendered
    assert "123****8901" in rendered


def test_participation_phrase_accepts_250_words_and_rejects_251():
    signature = [
        {
            "image_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7Z1LsAAAAASUVORK5CYII=",
            "name": "Signer",
            "title": "Director",
        }
    ]
    assert (
        len(
            _template_input(
                participation_text="word " * 250, signature_blocks=signature
            ).participation_text.split()
        )
        == 250
    )
    with pytest.raises(ValidationError, match="1 to 250 words"):
        _template_input(participation_text="word " * 251, signature_blocks=signature)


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


def test_svg_theme_rejects_active_content_and_external_references():
    with pytest.raises(ValidationError, match="unsupported element"):
        _template_input(
            background_svg='<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
        )
    with pytest.raises(ValidationError, match="unsafe attribute"):
        _template_input(
            background_svg='<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url(https://example.com/theme.svg#paint)"/></svg>'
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
