"""Events, participation and recognition."""

from app.modules.assistant.guidance.guides.guide import Guide

GUIDES = (
    Guide(
        "participation.discover",
        "Find and save volunteer events",
        "Open Discover Events to browse published opportunities available to you. Search by "
        "title, description or event type, and filter by in-person, virtual or hybrid "
        "format. Open an event to review dates, venue or meeting information, requirements "
        "and registration availability. Volunteers can bookmark events and revisit them in "
        "Saved Events.",
        "participation.discover",
        permissions=("activities.read",),
    ),
    Guide(
        "participation.register",
        "Register for an event or withdraw",
        "Open Discover Events, choose an opportunity and use its registration action. VMIS "
        "checks the audience, capacity, registration window, verified email, profile and "
        "applicable consent and eligibility requirements. Open the event from My "
        "Participation to withdraw before it starts. Enter a reason when prompted.",
        "participation.discover",
        permissions=("activities.read", "registrations.create"),
    ),
    Guide(
        "participation.attendance",
        "Track participation and scan attendance QR codes",
        "Open My Participation to view upcoming and completed registrations and attendance "
        "status. For a registered event, use the organizer's check-in and check-out QR "
        "codes during the scheduled event or day. Check-in records arrival. If you miss a "
        "scan or attendance needs review, contact the event organizer to confirm it. For "
        "multi-day events, each scheduled day has its own attendance.",
        "participation.attendance",
        permissions=("activities.read",),
    ),
    Guide(
        "participation.feedback",
        "Submit feedback for an event you attended",
        "After the event ends and your attendance is marked Present, open the event from My "
        "Participation and complete its feedback form if one was configured. Answer the "
        "required questions and submit. Your response is read-only after submission. Use "
        "the separate Feedback page for comments about VMIS itself.",
        "participation.attendance",
        permissions=("activities.read", "registrations.create"),
    ),
    Guide(
        "participation.credit",
        "Check service hours, progress and badges",
        "Open Volunteer Progress to review verified participation and coordinator hours, "
        "time awaiting review, and recognition milestones. Only confirmed present days "
        "contribute the credit configured for those days. Scan timestamps record attendance "
        "activity. For missing or incorrect credit, ask the organizer to check the "
        "corresponding attendance decision. Administrators earn hours and badges only "
        "when this is turned on in Event Settings.",
        "participation.credit",
        permissions=("hours.read",),
        version=2,
    ),
    Guide(
        "participation.certificate",
        "Download or verify an event certificate",
        "Open the event from My Participation and download the certificate when it appears. "
        "A completed event must have certificate release enabled, and the organizer must "
        "issue the certificate for eligible attendance with verified service hours. Anyone "
        "with the certificate's verification link can check whether it is valid, revoked or "
        "invalid.",
        "participation.attendance",
        permissions=("activities.read",),
    ),
    Guide(
        "events.browse",
        "Manage events and view the event calendar",
        "Open Events, then Manage Events to find events within your scope. Search or filter "
        "by status and open an event to see its details and available actions. Use Event "
        "Calendar to browse visible events by date.",
        "events.browse",
        permissions=("events.read",),
    ),
    Guide(
        "events.calendar",
        "Browse the Event Calendar",
        "Open Event Calendar and navigate to the date range you want to inspect. Select a "
        "visible event to open its details. Use Manage Events to search by name or "
        "lifecycle status.",
        "events.calendar",
        permissions=("events.read",),
    ),
    Guide(
        "events.create",
        "Create and publish an in-person, virtual or hybrid event",
        "From Manage Events, select Add events. Enter the title, description, event type, "
        "schedule and participation format. Add venue details for an in-person event and a "
        "meeting link for virtual participation. Review the registration window, capacity, "
        "audience, eligibility, daily sessions and credited hours as applicable. Add "
        "feedback questions and configure certificates if needed. Save as draft or publish "
        "when you have publication access. Audience choices depend on your current "
        "assignments and permissions.",
        "events.create",
        permissions=("events.read", "events.create"),
    ),
    Guide(
        "events.edit",
        "Edit an upcoming event or revise a rejected event",
        "Open Manage Events, select the event and choose Edit event. After volunteers "
        "register, schedule, venue or meeting details, audience, eligibility and credits "
        "are locked, and capacity cannot fall below existing registrations. Some published "
        "changes need review. If your event is rejected, read the reviewer note, edit it "
        "and resubmit using the available publication action.",
        "events.browse",
        permissions=("events.read", "events.update"),
    ),
    Guide(
        "events.review",
        "Review event publication or proposed changes",
        "Open a pending event or proposed change within your scope from Manage Events. "
        "Review the submitted details and select Approve or Reject when the review action "
        "appears. Give a reason when rejecting. Changes to a published event take effect "
        "only after approval where review is required.",
        "events.browse",
        permissions=("events.read", "events.approve"),
    ),
    Guide(
        "events.lifecycle",
        "Understand event status, completion and finalizing",
        "Published events appear as Open and can appear as Full when capacity is reached. "
        "An event reaches Completed when its scheduled end passes. Finalizing locks a "
        "completed event's attendance and service hours and shows the event as Finalized. "
        "Completed events are finalized automatically after the waiting period in Event "
        "Settings, or earlier by an organizer. A completed event cannot be finalized until "
        "unresolved attendance reviews are cleared. Authorized organizers can correct "
        "attendance on completed events before finalizing. Reports and certificates stay "
        "available afterwards.",
        "events.browse",
        permissions=("events.read",),
        version=2,
    ),
    Guide(
        "events.archive",
        "Cancel an event or finalize its records",
        "Open the event in Manage Events and use the available lifecycle action. To call "
        "off an event, choose Cancel and enter a reason. To lock a completed event's "
        "attendance and service hours, choose Finalize records. Resolve outstanding "
        "attendance reviews first. Cancelled events are already locked and are not "
        "finalized. Cancelling and finalizing keep participation records.",
        "events.browse",
        permissions=("events.read",),
        version=2,
        any_permissions=("events.archive", "events.cancel"),
    ),
    Guide(
        "events.settings",
        "Change event finalizing and administrator service hours",
        "Open Event Settings to turn automatic finalizing on or off and choose how many "
        "days after an event ends its records are locked, from 1 to 90 days. Events with "
        "attendance that still needs review are skipped until it is resolved. The same page "
        "decides whether administrators earn service hours and badges, which is off by "
        "default. Turning it off hides them without deleting anything.",
        "events.settings",
        permissions=("events.settings.read",),
        version=2,
    ),
    Guide(
        "events.roster",
        "View or export the event participant roster",
        "Open Manage Events, select an event and open Participants. Search or filter by "
        "registration or attendance status and select a day for multi-day events. Use "
        "Export to download matching roster rows as CSV or Excel. Open a registration to "
        "see individual attendance details.",
        "events.browse",
        permissions=("events.read", "registrations.read"),
    ),
    Guide(
        "events.attendance",
        "Mark, correct or import volunteer attendance",
        "Open the event's Participants list and choose a day if the event has daily "
        "sessions. Mark Present once the session starts and Absent once it ends. Authorized "
        "organizers can update one volunteer, use bulk attendance or import CSV or Excel "
        "with Registration ID and Attendance status. Review unresolved records after "
        "completion. Corrections are allowed until the event's records are finalized and "
        "update verified service-hour credit.",
        "events.browse",
        permissions=("events.read", "registrations.read", "checkins.record"),
        version=2,
    ),
    Guide(
        "events.qr",
        "Show check-in and check-out QR codes and attach attendance evidence",
        "Open a published event you manage and use its attendance QR controls. For a "
        "multi-day event, use the selected day's codes. Ask registered volunteers to scan "
        "the appropriate code during scheduled hours. If you have attendance management "
        "access, you can also attach evidence to a day from the roster.",
        "events.browse",
        permissions=("events.read",),
    ),
    Guide(
        "events.feedback",
        "Add event feedback questions and review responses",
        "While creating or editing an event with write access, use the Feedback step to add "
        "questions, choose answer formats and mark required answers. After the event, open "
        "its Feedback tab to see Summary, Question and Individual results or export "
        "available results as CSV or Excel. Existing responses can lock changes to the "
        "questions.",
        "events.browse",
        permissions=("events.read",),
    ),
    Guide(
        "events.report",
        "Submit an event report or export it as DOCX or PDF",
        "After the event ends, open its detail page in Manage Events and select Report. If "
        "you can edit the report, complete the overview and key achievements, fill "
        "applicable outcomes and budget fields, and attach evidence if available. Save a "
        "draft or submit the report for review. Event Reports lists submitted reports "
        "within your scope. Open a report and choose DOCX or PDF export where available.",
        "events.report",
        permissions=("events.read",),
    ),
    Guide(
        "events.contributions",
        "Assign an event co-manager or submit coordinator hours",
        "Open the event and select Contributions. Authorized organizers can grant eligible "
        "coordinators management access. A coordinator can submit their own eligible "
        "contribution hours for review. Use the status and review actions shown to see "
        "whether those hours have been verified.",
        "events.browse",
        permissions=("events.read",),
    ),
    Guide(
        "events.certificates",
        "Issue or revoke event certificates",
        "Open the completed event and use the certificate action if certificate release is "
        "enabled. Issue certificates for eligible volunteers with confirmed attendance and "
        "verified service hours. Repeating issuance does not duplicate an existing "
        "certificate. Authorized managers can revoke an issued certificate with a reason.",
        "events.browse",
        permissions=("events.read", "events.update"),
    ),
    Guide(
        "recognition.templates",
        "Manage event certificate templates",
        "Open Certificate Templates to view versions and preview the certificate layout. If "
        "you can manage templates, create or update a draft and activate the intended "
        "version. Issued certificates retain their signed snapshot.",
        "recognition.templates",
        permissions=("certificate_templates.read",),
    ),
    Guide(
        "recognition.rules",
        "Configure recognition levels and badge rules",
        "Open Badge Rules to review milestone thresholds and badge rules. If you have "
        "management access, open or add a rule, choose its recipient and measurement, and "
        "configure the threshold and available artwork and settings. Eligible automatic "
        "hour-threshold rules can award badges from verified service hours.",
        "recognition.rules",
        permissions=("badge_rules.read",),
    ),
)
