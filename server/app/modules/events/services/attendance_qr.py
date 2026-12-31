import base64
import textwrap
import zlib
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import qrcode
from fastapi import HTTPException
from PIL import Image, ImageDraw

from app.core.config import get_settings
from app.modules.events.models import Event, EventSession
from app.modules.events.schemas import (
    EventAttendanceQrCode,
    EventAttendanceQrs,
    EventSessionQrCodes,
)


def _pdf_literal(value: str) -> str:
    safe_value = value.encode("cp1252", "replace").decode("cp1252")
    return (
        "("
        + safe_value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        + ")"
    )


_ATTENDANCE_QR_COLOR = "#C2410C"


_ATTENDANCE_QR_BORDER_COLOR = "#FFD5AA"


_ATTENDANCE_QR_LOGO = Path(__file__).resolve().parents[1] / "vmis-logo.png"


def _branded_attendance_qr(qr: qrcode.QRCode) -> Image.Image:
    matrix = qr.get_matrix()
    module_size = 10
    side = len(matrix) * module_size
    image = Image.new("RGB", (side, side), "white")
    draw = ImageDraw.Draw(image)
    border = qr.border
    finder_starts = (
        (border, border),
        (len(matrix) - border - 7, border),
        (border, len(matrix) - border - 7),
    )
    for row_index, row in enumerate(matrix):
        for column, is_dark in enumerate(row):
            if not is_dark:
                continue
            in_finder = any(
                start_x <= column < start_x + 7 and start_y <= row_index < start_y + 7
                for start_x, start_y in finder_starts
            )
            x = column * module_size
            y = row_index * module_size
            draw.rectangle(
                (x, y, x + module_size - 1, y + module_size - 1),
                fill=_ATTENDANCE_QR_COLOR if in_finder else "#171717",
            )

    badge_size = round((len(matrix) - 2 * border) * module_size * 0.15)
    badge_left = (side - badge_size) // 2
    badge_top = (side - badge_size) // 2
    draw.rounded_rectangle(
        (
            badge_left,
            badge_top,
            badge_left + badge_size,
            badge_top + badge_size,
        ),
        radius=badge_size // 7,
        fill="white",
        outline=_ATTENDANCE_QR_BORDER_COLOR,
        width=max(2, module_size // 3),
    )
    with Image.open(_ATTENDANCE_QR_LOGO) as source:
        logo = source.convert("RGBA")
    logo.thumbnail((round(badge_size * 0.82), round(badge_size * 0.82)))
    image.paste(
        logo,
        ((side - logo.width) // 2, (side - logo.height) // 2),
        logo,
    )
    draw.rounded_rectangle(
        (2, 2, side - 3, side - 3),
        radius=module_size * 2,
        outline=_ATTENDANCE_QR_BORDER_COLOR,
        width=2,
    )
    return image


def _attendance_qr_pdf(
    image: Image.Image,
    label: str,
    event: Event,
    session: EventSession | None = None,
) -> str:
    page_width, page_height = 612, 792
    code_size = 370
    left = (page_width - code_size) / 2
    bottom = 170
    commands = ["1 1 1 rg", f"0 0 {page_width} {page_height} re f", "0 0 0 rg"]

    title_font_size = (
        24 if len(event.title) <= 40 else 20 if len(event.title) <= 75 else 16
    )
    title_width = 42 if title_font_size == 24 else 54 if title_font_size == 20 else 68
    title_lines = textwrap.wrap(
        event.title, width=title_width, break_long_words=True, break_on_hyphens=False
    ) or [event.title]
    y = 754.0
    for line in title_lines[:4]:
        x = max(36, (page_width - len(line) * title_font_size * 0.52) / 2)
        commands.append(
            f"BT /F2 {title_font_size} Tf {x:.2f} {y:.2f} Td {_pdf_literal(line)} Tj ET"
        )
        y -= title_font_size + 5

    timezone = ZoneInfo(event.timezone_name)

    def format_event_time(value: datetime | None) -> str:
        if value is None:
            return "Not set"
        return (
            value.astimezone(timezone)
            .strftime("%d %b %Y, %I:%M %p %Z")
            .replace(" 0", " ")
        )

    session_start = session.start_at if session else event.start_at
    session_end = session.end_at if session else event.end_at
    credited_hours = session.service_hours if session else event.service_hours
    if credited_hours is not None:
        duration_hours = credited_hours
        unit = "hour" if duration_hours == 1 else "hours"
        hours_label = f"{duration_hours:g} {unit}"
    elif session_start is not None and session_end is not None:
        duration_minutes = max(
            0, round((session_end - session_start).total_seconds() / 60)
        )
        scheduled_hours = duration_minutes / 60
        unit = "hour" if scheduled_hours == 1 else "hours"
        hours_label = f"{scheduled_hours:g} {unit}"
    else:
        hours_label = "Not set"

    hours_line = f"Scheduled volunteer hours: {hours_label}"
    x = max(36, (page_width - len(hours_line) * 14 * 0.52) / 2)
    commands.append(
        f"BT /F2 14 Tf {x:.2f} {y - 4:.2f} Td {_pdf_literal(hours_line)} Tj ET"
    )
    y -= 27
    if session is not None:
        session_heading = (
            f"Day {session.session_order + 1} · {session.session_date.isoformat()}"
        )
        x = max(36, (page_width - len(session_heading) * 12 * 0.5) / 2)
        commands.append(
            f"BT /F2 12 Tf {x:.2f} {y:.2f} Td {_pdf_literal(session_heading)} Tj ET"
        )
        y -= 19
    for line in (
        f"Starts: {format_event_time(session_start)}",
        f"Ends: {format_event_time(session_end)}",
    ):
        x = max(36, (page_width - len(line) * 12 * 0.5) / 2)
        commands.append(f"BT /F1 12 Tf {x:.2f} {y:.2f} Td {_pdf_literal(line)} Tj ET")
        y -= 19

    action_label = f"{label} QR code"
    action_y = max(558, min(590, y - 18))
    x = max(36, (page_width - len(action_label) * 16 * 0.52) / 2)
    commands.append(
        f"BT /F2 16 Tf {x:.2f} {action_y:.2f} Td {_pdf_literal(action_label)} Tj ET"
    )
    footer = "Scan with the VMIS application."
    footer_x = (page_width - len(footer) * 10 * 0.5) / 2
    commands.append(
        f"q {code_size} 0 0 {code_size} {left:.2f} {bottom:.2f} cm /Im1 Do Q"
    )
    commands.extend(
        [f"BT /F1 10 Tf {footer_x:.2f} 105 Td {_pdf_literal(footer)} Tj ET"]
    )
    stream = "\n".join(commands).encode("cp1252", "replace")
    image_data = zlib.compress(image.convert("RGB").tobytes())
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R /F2 6 0 R >> /XObject << /Im1 7 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length "
        + str(len(stream)).encode("ascii")
        + b" >>\nstream\n"
        + stream
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        (
            f"<< /Type /XObject /Subtype /Image /Width {image.width} /Height {image.height} "
            f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode "
            f"/Length {len(image_data)} >>\nstream\n"
        ).encode("ascii")
        + image_data
        + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return "data:application/pdf;base64," + base64.b64encode(pdf).decode("ascii")


def _attendance_qr_code(
    event: Event, action: str, session: EventSession | None = None
) -> EventAttendanceQrCode:
    header = 2 | (1 if action == "CHECK_OUT" else 0) | (4 if session else 0)
    token_data = bytes([header]) + event.id.bytes
    if session is not None:
        token_data += session.id.bytes
    token = base64.urlsafe_b64encode(token_data).decode("ascii").rstrip("=")
    attendance_url = (
        f"{get_settings().frontend_url.rstrip('/')}/dashboard/volunteer-events/"
        f"{event.id}?a={token}"
    )
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data(attendance_url)
    qr.make(fit=True)
    image = _branded_attendance_qr(qr)
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(
        image_bytes.getvalue()
    ).decode("ascii")
    return EventAttendanceQrCode(
        payload=attendance_url,
        image_data_url=data_url,
        pdf_data_url=_attendance_qr_pdf(
            image, action.replace("_", " ").title(), event, session
        ),
    )


def get_attendance_qrs(event: Event) -> EventAttendanceQrs:
    if event.status not in {"OPEN", "FULL", "COMPLETED"} or event.published_at is None:
        raise HTTPException(
            409,
            "Attendance QR codes are available for published events",
        )
    sessions = [
        EventSessionQrCodes(
            session_id=session.id,
            session_date=session.session_date,
            check_in=_attendance_qr_code(event, "CHECK_IN", session),
            check_out=_attendance_qr_code(event, "CHECK_OUT", session),
        )
        for session in event.sessions
    ]
    return EventAttendanceQrs(
        event_id=event.id,
        check_in=sessions[0].check_in
        if sessions
        else _attendance_qr_code(event, "CHECK_IN", None),
        check_out=sessions[0].check_out
        if sessions
        else _attendance_qr_code(event, "CHECK_OUT", None),
        sessions=sessions,
    )
