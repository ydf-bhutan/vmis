"""Readable certificate codes, fixed designs and template input rules."""

import re
from datetime import UTC, datetime
from decimal import Decimal
from io import BytesIO

import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.modules.events.schemas.certificate import EventCertificateTemplateInput
from app.modules.events.schemas.certificate_facts import (
    CertificateDetails,
    CertificateFacts,
    CertificateSignatory,
)
from app.modules.events.services.certificate_codes import (
    ALPHABET,
    new_certificate_code,
    normalize_certificate_code,
)
from app.modules.events.services.certificate_designs import render_certificate
from app.modules.events.services.certificate_facts import (
    date_range,
    detail_line,
    hours_text,
    strip_placeholders,
)
from app.modules.events.services.certificate_output import prepare_signature


def test_codes_are_readable_random_and_tolerate_typing_variations():
    codes = {new_certificate_code(2026) for _ in range(200)}
    assert len(codes) == 200
    for code in codes:
        assert re.fullmatch(rf"YVIA-2026-[{ALPHABET}]{{4}}-[{ALPHABET}]{{4}}", code)
        assert normalize_certificate_code(code) == code
        assert normalize_certificate_code(code.lower().replace("-", " ")) == code
    # Crockford base32 reads O as zero and I or L as one.
    assert normalize_certificate_code("yvia2026k7q4m9xo") == "YVIA-2026-K7Q4-M9X0"
    assert normalize_certificate_code("YVIA-2026-K7Q4-M9XL") == "YVIA-2026-K7Q4-M9X1"


@pytest.mark.parametrize(
    "value",
    [
        "",
        "YDF-2026-K7Q4-M9XD",
        "YVIA-26-K7Q4-M9XD",
        "YVIA-2026-K7Q4-M9X",
        "YVIA-2026-K7Q4-M9XU",
    ],
)
def test_malformed_codes_are_rejected(value):
    assert normalize_certificate_code(value) is None


def _facts(**changes) -> CertificateFacts:
    values = {
        "certificate_code": "YVIA-2026-K7Q4-M9XD",
        "kind": "EVENT",
        "recipient_name": "Tashi <b>Dema</b>",
        "title": "Certificate of Participation",
        "statement": "for volunteering with Young Volunteers In Action in",
        "event_title": "River clean-up & awareness",
        "event_type_name": "Community service",
        "event_start": datetime(2026, 3, 12, 3, tzinfo=UTC),
        "event_end": datetime(2026, 3, 14, 9, tzinfo=UTC),
        "verified_hours": Decimal("12.50"),
        "issued_at": datetime(2026, 12, 17, 5, tzinfo=UTC),
        "signatories": [
            CertificateSignatory(name="Karma Wangchuk", title="Executive Director")
        ],
    }
    values.update(changes)
    return CertificateFacts(**values)


@pytest.mark.parametrize("design", ["CLASSIC", "MODERN", "FRETWORK"])
def test_designs_escape_text_and_print_the_code_logos_and_verification(design):
    html = render_certificate(
        _facts(design=design), "https://vmis.example.org/verify/YVIA-2026-K7Q4-M9XD"
    )
    assert "Tashi &lt;b&gt;Dema&lt;/b&gt;" in html
    assert "<b>Dema</b>" not in html
    assert "River clean-up &amp; awareness" in html
    assert "YVIA-2026-K7Q4-M9XD" in html
    assert "Verify at vmis.example.org/verify" in html
    assert "Bhutan Youth Development Fund · Young Volunteers In Action" in html
    assert html.count("data:image/png;base64,") >= 3  # two logos and the QR code
    assert "Karma Wangchuk" in html and "Executive Director" in html
    assert "@page { size: A4 landscape" in html
    assert "<script" not in html and "http://" not in html.replace(
        "http://www.w3.org", ""
    )
    # Sentence case only: no shouted, letter-spaced capitals.
    assert "uppercase" not in html


def test_detail_line_respects_the_template_choices():
    facts = _facts()
    assert detail_line(facts) == (
        "12–14 March 2026 · Community service · 12.5 verified hours"
    )
    hidden = _facts(
        details=CertificateDetails(event_date=False, hours=False, event_type=False)
    )
    assert detail_line(hidden) == ""
    badge = _facts(kind="BADGE", event_title=None, badge_name="100 hours of service")
    assert detail_line(badge) == "12.5 verified hours"
    assert badge.subject == "100 hours of service"


def test_dates_and_hours_read_naturally():
    tz = "Asia/Thimphu"
    one = datetime(2026, 3, 12, 3, tzinfo=UTC)
    assert date_range(one, one, tz) == "12 March 2026"
    assert date_range(one, datetime(2026, 4, 2, 3, tzinfo=UTC), tz) == (
        "12 March – 2 April 2026"
    )
    assert date_range(one, datetime(2027, 1, 2, 3, tzinfo=UTC), tz) == (
        "12 March 2026 – 2 January 2027"
    )
    assert date_range(None, None, tz) == ""
    assert hours_text(Decimal("1.00")) == "1 verified hour"
    assert hours_text(Decimal("4.00")) == "4 verified hours"


def _input(**changes) -> dict:
    values = {
        "kind": "EVENT",
        "template_name": "Event participation",
        "design": "CLASSIC",
        "title": "Certificate of Participation",
        "statement": "for volunteering in",
        "signatories": [{"name": "Karma Wangchuk", "title": "Executive Director"}],
    }
    values.update(changes)
    return values


def test_template_input_keeps_choices_small_and_single_line():
    data = EventCertificateTemplateInput.model_validate(
        _input(title="  Certificate   of\nAppreciation ")
    )
    assert data.title == "Certificate of Appreciation"
    assert EventCertificateTemplateInput.model_validate(_input(signatories=[]))
    for changes in (
        {"title": "x" * 61},
        {"statement": "x" * 201},
        {"design": "CUSTOM"},
        {"kind": "OTHER"},
        {"signatories": [{"name": "A"}, {"name": "B"}, {"name": "C"}]},
        {"background_svg": "<svg/>"},
        {
            "signatories": [
                {"name": "A", "file_id": "00000000-0000-4000-8000-000000000001"},
                {"name": "B", "file_id": "00000000-0000-4000-8000-000000000001"},
            ]
        },
    ):
        with pytest.raises(ValidationError):
            EventCertificateTemplateInput.model_validate(_input(**changes))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "bearing CID No. {{volunteer_cid}} for volunteering in",
            "for volunteering in",
        ),
        ("for volunteering in {{event_title}}", "for volunteering in"),
        ("for {{ name }} , helping in", "for helping in"),
        ("for volunteering in", "for volunteering in"),
    ],
)
def test_old_placeholders_are_removed_from_statements(text, expected):
    assert strip_placeholders(text) == expected


def test_template_input_refuses_placeholders():
    for field in ("title", "statement", "template_name"):
        with pytest.raises(ValidationError, match="placeholders"):
            EventCertificateTemplateInput.model_validate(
                _input(**{field: "for {{volunteer_cid}} volunteering"})
            )
    assert EventCertificateTemplateInput.model_validate(_input(design="FRETWORK"))


def _encoded(image: Image.Image, fmt: str) -> bytes:
    out = BytesIO()
    image.save(out, format=fmt)
    return out.getvalue()


def test_small_signatures_are_trimmed_and_white_becomes_transparent():
    canvas = Image.new("RGB", (1600, 1000), "white")
    ImageDraw.Draw(canvas).line([(60, 80), (220, 110)], fill=(20, 30, 90), width=4)
    prepared = prepare_signature(_encoded(canvas, "JPEG"))
    assert prepared is not None
    result = Image.open(BytesIO(prepared))
    assert result.format == "PNG" and result.mode == "RGBA"
    # Only the ink and a small margin remain, so the box can scale it up.
    assert result.width < 260 and result.height < 80
    assert result.getpixel((0, 0))[3] == 0
    assert result.getchannel("A").getextrema()[1] == 255


def test_large_or_unreadable_signatures_are_handled():
    huge = Image.new("RGBA", (5000, 3000), (0, 0, 0, 0))
    ImageDraw.Draw(huge).rectangle((100, 100, 4900, 2900), outline="black", width=20)
    prepared = prepare_signature(_encoded(huge, "PNG"))
    assert prepared is not None
    width, height = Image.open(BytesIO(prepared)).size
    assert width <= 1200 and height <= 400
    assert prepare_signature(b"not an image") is None
    assert (
        prepare_signature(_encoded(Image.new("RGB", (50, 50), "white"), "PNG")) is None
    )
