# Events API Bruno collection

Open `server/vmis-api-docs` as the Bruno collection, choose an authenticated environment, and set `base_url` to the API root ending in `/api/v1`. Requests inherit `access_token`; required event or file IDs are request variables. Each request's Docs tab describes its route, permission, parameters/body, expected data, prerequisites, and common errors.

## Folders

- **Event Management**: create/list/read/publish/review/complete events and download event attachments.
- **Event Management** also includes **25 Calendar Events**, which returns the current user's visible events for a bounded timezone-aware date range.
- **Attendance**: retrieve organizer QR images and scan a check-in/check-out QR as the registered volunteer.
- **Reporting and Feedback**: save/read reports, download report evidence, submit feedback once, and review feedback.
- **Volunteer Event Operations**: discover/save events, inspect details, register/withdraw, view participation, and retrieve certificate details.

## Suggested workflow

1. Create an event draft with **01 Create Draft**. Its response saves `event_id`; replace `event_type_id` with an active event type UUID.
2. Publish the event with **04 Submit for Approval**. Depending on the creator's coordinator assignment, it is submitted for review or published directly. If review is required, use **05 Review Event** with an approver account.
3. Volunteers use **15 Discover Volunteer Events**, **14 Volunteer Event Details**, and **24 Register for Event**. Their active registrations appear in **19 My Participation**.
4. Event coordinators retrieve the event's check-in and check-out codes with **06 Attendance QR**. Volunteers scan them with **21 Scan Attendance QR** while signed in and during event hours. Only the volunteer's own active registration can be updated; check-out requires check-in.
5. After the event ends and attendance is marked present, volunteers can preview/print a participation certificate from the event details. **22 My Event Certificate** returns the certificate details used by the client preview; choose Save as PDF from the browser print dialog to download.
6. A volunteer marked present can submit feedback once with **12 Submit Event Feedback**. After submission, the volunteer can view it but cannot edit it. Organizers can list feedback with **13 List Event Feedback**.
7. Organizers can mark the event completed when permitted, then save/read the event report with **10**, **09**, and **08**. Download report evidence through **23 Report Evidence Download URL**.

The full contracts and business rules are in [server/docs/events-api.md](../../docs/events-api.md). The API does not issue service-hour values; this certificate confirms participation based on the recorded attendance state. The certificate endpoint returns metadata; the client creates a printable preview and uses the browser's print dialog to save a PDF.
