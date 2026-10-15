# Certificate, PDF, and QR tools

Reviewed against the current source on 15 October 2026. This report describes the event participation certificate and attendance QR workflows present in this checkout. It distinguishes certificate PDF creation from PDF attachments stored in VMIS.

The repository's 10 October status snapshot and feature inventory predate this checked source and state that certificates are absent. The event participation certificate flow described here is present in the current event API and client. It is separate from automatic recognition or award issuance.

## Certificate design, template, and generation

The certificate is a browser-rendered page section in [`volunteer-event-details-page.tsx`](../client/features/events/pages/volunteer-event-details-page.tsx). Its design is written directly in JSX with Tailwind classes and a print-specific CSS block. The page has a preview action and a “Download certificate” action. There is no separate certificate design editor, template file, or PDF rendering service in this flow.

The client requests `GET /api/v1/events/{event_id}/certificate/me`. The FastAPI route delegates to the event service, which returns certificate data as JSON: the volunteer name, event details, issue date, and certificate number. The service only returns it for the signed-in volunteer’s active registration when attendance is `PRESENT` and the event has ended or is completed. The number is formatted as `VMIS-{year}-{registration-id-prefix}`.

The client renders the returned data into the certificate markup. Clicking **Download certificate** loads that data if needed, opens `window.print()`, and relies on the browser’s print dialog. The user can select **Save as PDF** there. The print CSS hides the rest of the page and prints the certificate section.

**PDF tool used for certificates:** the browser’s built-in print-to-PDF feature. The certificate path does not use a server PDF renderer or a JavaScript PDF package such as jsPDF or React PDF. The API returns certificate data, not a PDF file or download URL.

## PDF attachments and downloads

Event PDFs attached to event records use a different flow from certificate PDFs. The event form validates that an attachment is a PDF and no larger than 10 MB, calculates a SHA-256 checksum, and creates an upload session through the Files API. The client uploads bytes directly to private object storage using the signed URL and required headers, then calls the Files API to complete and verify the upload. The event is saved with the resulting file IDs.

When a user downloads an event attachment, the client requests an event-scoped download URL. The backend checks that the file is attached to that event and that the requester is allowed to access the event, then checks that the stored file is ready and intact. It returns a short-lived, presigned storage URL. The client validates the URL and opens it in a new tab, where the browser downloads the file. The VMIS access token is not sent to the storage URL.

Relevant code: [`event-upload.ts`](../client/features/events/api/event-upload.ts), [`events-api.ts`](../client/features/events/api/events-api.ts), the event attachment route in [`events.py`](../server/app/modules/events/routers/events.py), and [`files.py`](../server/app/modules/files/services/files.py).

## Attendance QR generation

The backend generates separate check-in and check-out QR codes in [`events.py`](../server/app/modules/events/services/events.py), using the Python `qrcode` package and Pillow to save each image as PNG. The API returns both the QR contents and a `data:image/png;base64,...` image URL. The event details page displays those images and offers a PNG download.

The QR encodes compact JSON containing the format marker (`VMIS_EVENT_ATTENDANCE`), version (`1`), event ID, and action (`CHECK_IN` or `CHECK_OUT`). The QR is an event/action identifier; the scan request still requires an authenticated volunteer and is validated by the backend.

Relevant code: the `qrcode` and `pillow` dependencies in [`pyproject.toml`](../server/pyproject.toml), the attendance QR route in [`events.py`](../server/app/modules/events/routers/events.py), and the attendance QR display in [`event-details-page.tsx`](../client/features/events/pages/event-details-page.tsx).

## QR scanning and why these tools are used

The **My Participation** page in [`my-participation-page.tsx`](../client/features/events/pages/my-participation-page.tsx) uses:

- The browser `BarcodeDetector` API when the browser provides it.
- The `jsqr` JavaScript package as a decoder fallback and for uploaded QR images.
- `navigator.mediaDevices.getUserMedia()` to request a camera stream. The page prefers the rear-facing camera on devices that have one.
- A file picker for PNG, JPEG, or WebP QR images, plus a text-paste fallback when camera scanning is unavailable.

This lets the page use native browser decoding where supported while retaining a JavaScript fallback for browsers without `BarcodeDetector`. The upload and paste paths also help when camera permission is unavailable. Camera access generally requires localhost or HTTPS, as indicated by the UI error handling.

After decoding, the client posts the QR contents to `POST /api/v1/events/attendance/scan` using the authenticated API client. The server checks the payload format and action, active volunteer role, event publication/cancellation state, event time window, and the signed-in volunteer’s active registration. Check-out is rejected until check-in has been recorded. The service records attendance in the registration; the QR image itself does not make the attendance decision.

## Tool summary

| Task | Tool or mechanism | Result |
| --- | --- | --- |
| Certificate layout | React JSX, Tailwind classes, and print CSS | Printable certificate preview in the volunteer event page |
| Certificate PDF | Browser print dialog (`window.print()`) | User selects **Save as PDF** |
| Event PDF attachment storage | VMIS Files API plus presigned private object-storage upload | Verified file referenced by the event |
| Event PDF attachment download | Authorized API URL request plus short-lived presigned storage URL | Browser downloads the stored attachment |
| Attendance QR image creation | Python `qrcode` and Pillow | PNG QR data URLs for check-in and check-out |
| Attendance QR decoding | Browser `BarcodeDetector` with `jsqr` fallback | QR payload submitted to the authenticated attendance API |

## Source references

- [Event API guide](../server/docs/events-api.md)
- [Event certificate UI and print behavior](../client/features/events/pages/volunteer-event-details-page.tsx)
- [QR scan UI and camera/image fallbacks](../client/features/events/pages/my-participation-page.tsx)
- [Event QR generation and attendance/certificate rules](../server/app/modules/events/services/events.py)
- [Event API routes](../server/app/modules/events/routers/events.py)
- [Event PDF upload helper](../client/features/events/api/event-upload.ts)
- [Private storage guide](../server/docs/storage.md)
