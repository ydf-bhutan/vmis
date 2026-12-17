from decimal import Decimal
from io import BytesIO

import pytest
from fastapi import HTTPException
from PIL import Image
from pydantic import ValidationError

from app.modules.badge_rules.schemas.badge_rule import BadgeRuleCreate
from app.modules.files.services.badge_artwork import validate_badge_artwork
from tests.support.badges import payload


@pytest.mark.parametrize(
    "changes",
    [
        {"name": " "},
        {"name": "x" * 256},
        {"description": "x" * 10001},
        {"threshold_value": None},
        {"threshold_value": 0},
        {"threshold_value": -1},
        {"threshold_value": True},
        {"threshold_value": "NaN"},
        {"threshold_value": "Infinity"},
        {"threshold_value": "1.001"},
        {"threshold_value": "10000000000"},
        {"measurement_type": "UNKNOWN"},
        {"award_method": "UNKNOWN"},
        {"eligible_user_type": "UNKNOWN"},
        {"measurement_type": "COORDINATOR_SERVICE_YEARS"},
        {"measurement_type": "VERIFIED_ACHIEVEMENT"},
        {"effective_at": "2026-10-08T10:00:00"},
        {"expires_at": "2026-10-08T09:00:00+06:00"},
        {"is_active": "false"},
        {"code": "OVERRIDE"},
    ],
)
def test_invalid_rule_contract(changes):
    with pytest.raises(ValidationError):
        BadgeRuleCreate(**payload(**changes))


@pytest.mark.parametrize("recipient", ["VOLUNTEER", "COORDINATOR", "BOTH"])
def test_service_hour_rules_apply_to_everyone(recipient):
    # Verified service hours include coordinator contributions, so an hours
    # rule is never limited to volunteers or to coordinators.
    rule = BadgeRuleCreate(**payload(eligible_user_type=recipient))
    assert rule.eligible_user_type == "BOTH"


def test_normalization_and_valid_combinations():
    row = BadgeRuleCreate(
        **payload(name=" Bronze ", description=" ", threshold_value="0.25")
    )
    assert row.name == "Bronze" and row.description is None
    assert row.threshold_value == Decimal("0.25")
    assert (
        BadgeRuleCreate(
            **payload(
                measurement_type="VERIFIED_ACHIEVEMENT",
                threshold_value=None,
                award_method="MANUAL",
            )
        ).threshold_value
        is None
    )
    assert (
        BadgeRuleCreate(
            **payload(
                measurement_type="COORDINATOR_SERVICE_YEARS",
                eligible_user_type="COORDINATOR",
                threshold_value="1",
            )
        ).eligible_user_type
        == "COORDINATOR"
    )


@pytest.mark.parametrize(
    "source",
    [
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',
        '<svg xmlns="http://www.w3.org/2000/svg"><foreignObject/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="https://evil.test/a"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><use href="#a"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><path style="fill:red"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><path fill="url(https://evil.test/a)"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><animate attributeName="href"/></svg>',
        '<!DOCTYPE svg [<!ENTITY x "boom">]><svg>&x;</svg>',
        '<svg xmlns="http://evil.test/svg"/>',
        '<svg width="4097"/>',
        '<svg viewBox="0 0 NaN 10"/>',
        "<svg>" + "<g>" * 33 + "</g>" * 33 + "</svg>",
        "<svg>" + "<path/>" * 2001 + "</svg>",
        "<html/>",
    ],
)
def test_unsafe_or_unbounded_svg_is_rejected(source):
    with pytest.raises(HTTPException) as exc:
        validate_badge_artwork(source.encode(), "image/svg+xml")
    assert exc.value.status_code == 422


@pytest.mark.parametrize(
    "raster_format,mime", [("PNG", "image/png"), ("WEBP", "image/webp")]
)
def test_verified_static_svg_and_raster(raster_format, mime):
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"><defs><linearGradient id="gold"><stop offset="0" stop-color="#fff"/></linearGradient></defs><circle cx="16" cy="16" r="10" fill="url(#gold)"/></svg>'
    assert validate_badge_artwork(svg, "image/svg+xml") == {
        "badge_artwork_validated": True
    }
    out = BytesIO()
    Image.new("RGB", (32, 24)).save(out, format=raster_format)
    assert validate_badge_artwork(out.getvalue(), mime) == {
        "badge_artwork_validated": True,
        "width": 32,
        "height": 24,
    }
    with pytest.raises(HTTPException):
        validate_badge_artwork(out.getvalue()[:16], mime)


def test_animated_webp_is_rejected():
    out = BytesIO()
    Image.new("RGB", (32, 24), "red").save(
        out,
        format="WEBP",
        save_all=True,
        append_images=[Image.new("RGB", (32, 24), "blue")],
        duration=100,
    )

    with pytest.raises(HTTPException) as error:
        validate_badge_artwork(out.getvalue(), "image/webp")
    assert error.value.status_code == 422


@pytest.mark.parametrize(
    "source",
    [
        '<svg xmlns="http://www.w3.org/2000/svg"><path fill="u\\72l(https://evil.test/a)"/></svg>',
        '<?xml-stylesheet href="https://evil.test/a.css"?><svg/>',
        '<?xml version="1.0" encoding="UTF-16"?><svg/>',
    ],
)
def test_svg_css_escapes_processing_instructions_and_encoding_are_rejected(source):
    with pytest.raises(HTTPException):
        validate_badge_artwork(source.encode(), "image/svg+xml")
