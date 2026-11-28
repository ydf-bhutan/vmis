"""Validation and placeholder rules for uploaded certificate HTML templates."""

from __future__ import annotations

import base64
import binascii
import re
from html.parser import HTMLParser

CERTIFICATE_TEMPLATE_FIELDS = frozenset(
    {
        "participant_name",
        "volunteer_cid",
        "volunteer_hours",
        "event_name",
        "event_date",
        "event_type",
        "certificate_number",
        "organization_name",
        "signer_name",
        "signer_title",
        "issue_date",
        "verification_url",
        "verification_qr_data",
    }
)
_PLACEHOLDER = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")
_ANY_PLACEHOLDER_MARKER = re.compile(r"\{\{.*?\}\}", re.DOTALL)
_CSS_URL = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE)
_INLINE_IMAGE = re.compile(
    r"data:image/(png|jpeg);base64,([A-Za-z0-9+/=]+)", re.IGNORECASE
)


def _validate_inline_image(value: str) -> bool:
    match = _INLINE_IMAGE.fullmatch(value.strip())
    if match is None:
        return False
    try:
        content = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError):
        return False
    return (
        bool(content)
        and len(content) <= 200_000
        and (
            content.startswith(b"\x89PNG\r\n\x1a\n")
            if match.group(1).lower() == "png"
            else content.startswith(b"\xff\xd8\xff")
        )
    )


def _validate_css(value: str) -> None:
    lowered = value.lower()
    if any(
        token in lowered
        for token in (
            "@import",
            "expression(",
            "javascript:",
            "file:",
            "http:",
            "https:",
            "-moz-binding",
            "behavior:",
        )
    ):
        raise ValueError("Certificate CSS cannot load external content or scripts")
    for match in _CSS_URL.finditer(value):
        if not _validate_inline_image(match.group(2)):
            raise ValueError(
                "Certificate CSS images must be embedded PNG or JPEG files"
            )
    if "url(" in _CSS_URL.sub("", value).lower():
        raise ValueError("Certificate CSS contains an invalid image reference")


class _CertificateTemplateValidator(HTMLParser):
    _allowed_tags = frozenset(
        {
            "html",
            "head",
            "body",
            "title",
            "meta",
            "style",
            "main",
            "header",
            "footer",
            "section",
            "article",
            "div",
            "span",
            "p",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "strong",
            "b",
            "em",
            "i",
            "u",
            "small",
            "sub",
            "sup",
            "br",
            "hr",
            "img",
            "table",
            "thead",
            "tbody",
            "tfoot",
            "tr",
            "th",
            "td",
            "ol",
            "ul",
            "li",
        }
    )
    _allowed_attributes = frozenset(
        {
            "id",
            "class",
            "style",
            "width",
            "height",
            "align",
            "colspan",
            "rowspan",
            "alt",
            "src",
            "charset",
            "name",
            "content",
            "lang",
            "dir",
        }
    )
    _void_tags = frozenset({"meta", "img", "br", "hr"})
    _blocked_tags = frozenset(
        {
            "script",
            "iframe",
            "object",
            "embed",
            "form",
            "input",
            "button",
            "link",
            "base",
            "svg",
            "math",
            "video",
            "audio",
            "source",
        }
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.open_tags: list[str] = []
        self.in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in self._blocked_tags or tag not in self._allowed_tags:
            raise ValueError(
                f"The <{tag}> element is not allowed in certificate templates"
            )
        attributes = dict(attrs)
        for name, value in attrs:
            name = name.lower()
            if (
                name not in self._allowed_attributes
                or name.startswith("on")
                or name in {"srcdoc", "formaction", "xlink:href"}
            ):
                raise ValueError(
                    "Certificate templates contain an unsupported attribute"
                )
            if name == "src" and (
                value is None
                or not (
                    value.strip() == "{{verification_qr_data}}"
                    or _validate_inline_image(value)
                )
            ):
                raise ValueError(
                    "Certificate images must be embedded PNG or JPEG files"
                )
            if name == "style" and value is not None:
                _validate_css(value)
        if tag == "meta" and "http-equiv" in attributes:
            raise ValueError("Certificate templates cannot redirect the browser")
        if tag not in self._void_tags:
            self.open_tags.append(tag)
        if tag == "style":
            self.in_style = True

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self._void_tags:
            raise ValueError(f"The </{tag}> closing tag is invalid")
        if tag not in self.open_tags:
            raise ValueError(f"The </{tag}> closing tag is unmatched")
        while self.open_tags:
            popped = self.open_tags.pop()
            if popped == tag:
                break
        if tag == "style":
            self.in_style = False

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in self._void_tags:
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self.in_style:
            _validate_css(data)

    def handle_decl(self, decl: str) -> None:
        if decl.strip().lower() != "doctype html":
            raise ValueError("Only the HTML5 doctype is allowed")

    def unknown_decl(self, data: str) -> None:
        raise ValueError("Unsupported declaration in certificate template")


def validate_certificate_html_template(value: str) -> str:
    """Accept self-contained presentation HTML with fixed, allowlisted tokens."""
    document = value.strip()
    if not document:
        raise ValueError("Choose a non-empty HTML certificate template")
    if len(document.encode("utf-8")) > 500_000:
        raise ValueError("HTML certificate templates must be no larger than 500 KB")
    if not re.search(r"<html\b", document, re.IGNORECASE) or not re.search(
        r"</html\s*>", document, re.IGNORECASE
    ):
        raise ValueError("Upload a complete HTML document with html start and end tags")
    try:
        parser = _CertificateTemplateValidator()
        parser.feed(document)
        parser.close()
    except ValueError:
        raise
    except Exception as error:  # HTMLParser raises more than one parse exception.
        raise ValueError("The certificate template HTML could not be parsed") from error
    if parser.open_tags:
        raise ValueError("The certificate template contains unclosed HTML elements")
    placeholders = _PLACEHOLDER.findall(document)
    if _ANY_PLACEHOLDER_MARKER.sub("", document).find("{{") >= 0 or any(
        field not in CERTIFICATE_TEMPLATE_FIELDS for field in placeholders
    ):
        allowed = ", ".join(sorted(CERTIFICATE_TEMPLATE_FIELDS))
        raise ValueError(f"Use only these certificate placeholders: {allowed}")
    return document
