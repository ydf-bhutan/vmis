import re

from fastapi import Response

from app.modules.files.services.validation import content_disposition
from app.shared import PaginationParams
from app.shared.responses import PaginationMeta


def event_export_content_disposition(
    event_title: str, description: str, extension: str
) -> str:
    safe_title = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]+', "-", event_title)
    safe_title = " ".join(safe_title.split()).strip(" .-")[:120].rstrip(" .-")
    return content_disposition(f"{safe_title or 'Event'} - {description}.{extension}")


def page_meta(pagination: PaginationParams, total: int) -> PaginationMeta:
    pages = max(1, -(-total // pagination.page_size))
    return PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )


def pdf_response(pdf: bytes, filename: str) -> Response:
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
