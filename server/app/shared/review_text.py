"""Bounded, sanitized review reasons; plain text remains available to old readers."""

import unicodedata
from html.parser import HTMLParser
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, Field

from app.modules.announcements.services.sanitizer import sanitize_html
from app.shared.workflow_schemas import Input

REVIEW_TEXT_LIMIT = 2000
REVIEW_HTML_LIMIT = 12000


def review_plain_text(value: str) -> str:
    class Text(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.parts: list[str] = []
            self.depth = 0

        def handle_data(self, data: str) -> None:
            self.parts.append(data)

        def handle_endtag(self, tag: str) -> None:
            if tag != "br":
                self.depth = max(0, self.depth - 1)
            if tag in {"p", "div", "li", "h1", "h2", "h3", "blockquote"}:
                self.parts.append(" ")

        def handle_starttag(
            self, tag: str, attrs: list[tuple[str, str | None]]
        ) -> None:
            if tag == "br":
                self.parts.append(" ")
            else:
                self.depth += 1
                if self.depth > 32:
                    raise ValueError(
                        "Use simpler formatting; at most 32 nested levels are allowed"
                    )

    parser = Text()
    parser.feed(value)
    return " ".join("".join(parser.parts).split())


def review_reason(value: str) -> str:
    html = sanitize_html(value)
    text = review_plain_text(html)
    visible = "".join(c for c in text if unicodedata.category(c) != "Cf").strip()
    if not visible:
        raise ValueError("A review reason is required")
    if len(text) > REVIEW_TEXT_LIMIT or len(html) > REVIEW_HTML_LIMIT:
        raise ValueError(
            "Review reasons allow 2,000 characters and 12,000 HTML characters"
        )
    return html


def optional_review_message(value: str | None) -> str | None:
    """Normalize and sanitize an optional rich-text message from an applicant."""
    if value is None or not value.strip():
        return None
    html = review_reason(value)
    if len(review_plain_text(html)) > REVIEW_TEXT_LIMIT:
        raise ValueError("Messages allow up to 2,000 characters")
    return html


RichReason = Annotated[
    str, Field(max_length=REVIEW_HTML_LIMIT), AfterValidator(review_reason)
]


class RichReview(Input):
    comment: RichReason


class OptionalRichReview(Input):
    comment: RichReason | None = None


class ConsentRichReview(RichReview):
    expected_updated_at: AwareDatetime | None = None


class OptionalConsentRichReview(OptionalRichReview):
    expected_updated_at: AwareDatetime | None = None
