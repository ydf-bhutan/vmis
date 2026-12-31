"""Markdown has no signature, so its whole content decides."""

import pytest
from fastapi import HTTPException

from app.modules.files.services.validation import (
    MARKDOWN,
    detect_resource_document_mime,
)


@pytest.mark.parametrize(
    "content",
    [
        b"# Title\n\nA line.\r\n\t- item\n",
        "\ufeff# With a byte order mark\n".encode(),
        "| Nu. | འབྲུག |\n| --- | --- |\n".encode(),
    ],
)
def test_readable_text_is_accepted(content: bytes):
    assert detect_resource_document_mime(content, MARKDOWN) == MARKDOWN


@pytest.mark.parametrize(
    "content",
    [
        b"%PDF-1.7\n1 0 obj",
        b"\n%PDF-1.7 behind a line break",
        b"PK\x03\x04 a zip file",
        b"\x89PNG\r\n\x1a\n",
        b"text with a \x00 byte",
        b"text with an escape \x1b[31m code",
        "UTF-16 text".encode("utf-16"),
        b"caf\xe9 in an older encoding",
        b"  \n \n",
    ],
)
def test_other_content_named_markdown_is_refused(content: bytes):
    with pytest.raises(HTTPException) as error:
        detect_resource_document_mime(content, MARKDOWN)
    assert error.value.status_code == 422


def test_other_types_are_still_detected_by_signature():
    assert (
        detect_resource_document_mime(b"%PDF-1.7\n1 0 obj", "application/pdf")
        == "application/pdf"
    )
