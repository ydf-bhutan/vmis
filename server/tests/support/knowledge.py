"""Knowledge Base helpers: a signed-in administrator, uploads and processed versions."""

import uuid

from app.modules.knowledge.models import KnowledgeSection, KnowledgeVersion
from tests.support import files as file_tests

DOCUMENTS = "/api/v1/knowledge/documents"
TEXT = "# Volunteer handbook\n\nReports are due on the 5th of every month.\n"


def body(**changes):
    return {
        "title": "Volunteer handbook",
        "category": "PROCEDURES",
        "access_all": True,
        "role_ids": [],
        "review_date": None,
        **changes,
    }


async def upload(
    w, content: bytes = TEXT.encode(), *, name="handbook.md", user="admin"
):
    """Send a file through the real upload steps, with storage replaced."""
    mime = "application/pdf" if name.endswith(".pdf") else "text/markdown"
    context = (w["client"], w["db"], w["storage"], None, None, w["headers"][user])
    result, session = await file_tests.initiate(
        context,
        body=content,
        filename=name,
        content_type=mime,
        purpose="KNOWLEDGE_DOCUMENT",
    )
    file_tests.put(context, result, session, content, mime=mime)
    response = await file_tests.complete(context, result)
    assert response.status_code == 200, response.text
    return result["file_id"]


async def call(w, method, path="", json=None, *, user="admin", expected=200):
    response = await w["client"].request(
        method, DOCUMENTS + path, json=json, headers=w["headers"][user]
    )
    assert response.status_code == expected, response.text
    return response.json().get("data") if response.content else None


async def mark_ready(w, document, *, text="Reports are due on the 5th of every month."):
    """Stand in for the worker, for tests about the API alone."""
    version = await w["db"].get(
        KnowledgeVersion, uuid.UUID(document["latest_version"]["id"])
    )
    version.status = "READY"
    version.error_code = None
    w["db"].add(
        KnowledgeSection(
            version_id=version.id, position=0, headings=["Reports"], content=text
        )
    )
    await w["db"].commit()
    return str(version.id)
