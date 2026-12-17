"""Validate static badge artwork before allowing private inline display."""

import math
import re
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from fastapi import HTTPException

from app.modules.files.services.avatar_images import validate_static_raster

SVG_NS = "http://www.w3.org/2000/svg"
TAGS = {
    "svg",
    "g",
    "path",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
    "defs",
    "linearGradient",
    "radialGradient",
    "stop",
    "clipPath",
    "title",
    "desc",
}
ATTRIBUTES = {
    "id",
    "version",
    "width",
    "height",
    "viewBox",
    "preserveAspectRatio",
    "x",
    "y",
    "x1",
    "y1",
    "x2",
    "y2",
    "cx",
    "cy",
    "r",
    "rx",
    "ry",
    "d",
    "points",
    "transform",
    "fill",
    "fill-opacity",
    "fill-rule",
    "stroke",
    "stroke-width",
    "stroke-opacity",
    "stroke-linecap",
    "stroke-linejoin",
    "stroke-miterlimit",
    "stroke-dasharray",
    "stroke-dashoffset",
    "opacity",
    "color",
    "clip-path",
    "clip-rule",
    "gradientUnits",
    "gradientTransform",
    "offset",
    "stop-color",
    "stop-opacity",
    "spreadMethod",
    "fx",
    "fy",
    "fr",
    "vector-effect",
}
LOCAL_URL = re.compile(r"url\(\s*#[A-Za-z_][A-Za-z0-9_.-]{0,127}\s*\)", re.IGNORECASE)
RASTER_FORMATS = {"image/png": "PNG", "image/webp": "WEBP"}


def validate_badge_artwork(content: bytes, mime: str) -> dict[str, int | bool]:
    if mime in RASTER_FORMATS:
        return {
            "badge_artwork_validated": True,
            **validate_static_raster(content, mime, RASTER_FORMATS),
        }
    if mime != "image/svg+xml":
        raise HTTPException(422, "Badge artwork must be PNG, WebP, or a static SVG")
    try:
        source = content.decode("utf-8-sig")
        if "\x00" in source:
            raise ValueError("Invalid SVG encoding")
        if re.search(r"<\?(?!xml(?:\s|\?>))", source, flags=re.IGNORECASE):
            raise ValueError("SVG processing instructions are not supported")
        declaration = re.match(r"\s*<\?xml\s+(.*?)\?>", source, flags=re.DOTALL)
        if declaration:
            encoding = re.search(
                r"encoding\s*=\s*['\"]([^'\"]+)['\"]",
                declaration[1],
                flags=re.IGNORECASE,
            )
            if encoding and encoding[1].lower() not in {"utf-8", "utf8"}:
                raise ValueError("Only UTF-8 SVG is supported")
        root = fromstring(
            source, forbid_dtd=True, forbid_entities=True, forbid_external=True
        )
        if root.tag not in {"svg", f"{{{SVG_NS}}}svg"}:
            raise ValueError("SVG root required")
        stack, nodes = [(root, 1)], 0
        while stack:
            node, depth = stack.pop()
            nodes += 1
            tag = str(node.tag)
            if tag.startswith(f"{{{SVG_NS}}}"):
                tag = tag[len(SVG_NS) + 2 :]
            if depth > 32 or nodes > 2000 or tag not in TAGS:
                raise ValueError("Unsupported SVG content")
            for name, value in node.attrib.items():
                if "\\" in value:
                    raise ValueError("SVG CSS escape sequences are not supported")
                if name not in ATTRIBUTES or len(value) > (
                    100000 if name in {"d", "points"} else 4096
                ):
                    raise ValueError("Unsupported SVG attribute")
                if name == "id" and not re.fullmatch(
                    r"[A-Za-z_][A-Za-z0-9_.-]{0,127}", value
                ):
                    raise ValueError("Invalid SVG ID")
                if "url" in value.lower() and not LOCAL_URL.fullmatch(value.strip()):
                    raise ValueError("Only local SVG paint references are supported")
            stack.extend((child, depth + 1) for child in node)
        for attr in ("width", "height"):
            value = root.attrib.get(attr)
            if value:
                percent = value.endswith("%")
                dimension = float(value.removesuffix("%").removesuffix("px"))
                if not math.isfinite(dimension) or not 0 < dimension <= (
                    100 if percent else 4096
                ):
                    raise ValueError("SVG dimensions exceed 4096 pixels")
        if "viewBox" in root.attrib:
            values = [
                float(v) for v in re.split(r"[\s,]+", root.attrib["viewBox"].strip())
            ]
            if (
                len(values) != 4
                or not all(math.isfinite(v) for v in values)
                or not 0 < values[2] <= 4096
                or not 0 < values[3] <= 4096
            ):
                raise ValueError("Invalid SVG viewBox")
        return {"badge_artwork_validated": True}
    except (ValueError, UnicodeError, ParseError, DefusedXmlException):
        raise HTTPException(
            422,
            "Choose a valid static SVG: no scripts, styles, embedded images, external references, or XML entities; at most 2000 elements and 4096-pixel dimensions.",
        ) from None
