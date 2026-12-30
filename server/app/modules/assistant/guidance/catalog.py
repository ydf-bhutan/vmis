"""Version-controlled help content. Review against the UI before publishing."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Guide:
    id: str
    title: str
    content: str
    route_key: str
    permissions: tuple[str, ...] = ()
    version: int = 1
    any_permissions: tuple[str, ...] = ()


# Only routes in this mapping can be returned as navigation links.
ROUTES = {
    "security": "/dashboard/settings/security",
    "account": "/dashboard/settings",
    "username": "/dashboard/settings/edit",
    "profile": "/dashboard/profile",
    "identity": "/dashboard/profile/identity",
    "photo": "/dashboard/profile/photo",
    "personal": "/dashboard/profile/edit",
    "bio": "/dashboard/profile/bio",
    "programme": "/dashboard/profile/programme",
    "dashboard.overview": "/dashboard",
    "account.sign_in": "/login",
    "onboarding.register": "/signup",
    "onboarding.participation": "/dashboard/profile/participation",
    "profile.affiliations": "/dashboard/my-organizations",
    "portfolio.submit": "/dashboard/my-skills-achievements",
    "portfolio.review": "/dashboard/skills-achievements-review",
    "portfolio.policy": "/dashboard/portfolio-review-settings",
    "participation.discover": "/dashboard/volunteer-events",
    "participation.attendance": "/dashboard/my-participation",
    "participation.credit": "/dashboard/volunteer-progress",
    "events.browse": "/dashboard/events",
    "events.calendar": "/dashboard/event-calendar",
    "events.create": "/dashboard/events/new",
    "events.report": "/dashboard/events/reports",
    "events.settings": "/dashboard/event-settings",
    "recognition.templates": "/dashboard/certificate-templates",
    "recognition.rules": "/dashboard/badge-rules",
    "people.volunteers": "/dashboard/volunteers",
    "people.shortlists": "/dashboard/volunteers?tab=shortlists",
    "people.coordinators": "/dashboard/coordinators",
    "people.public_profile": "/dashboard/my-public-coordinator-profile",
    "people.public_directory": "/coordinators",
    "people.public_review": "/dashboard/coordinators/public-profiles",
    "people.applicant": "/dashboard/my-coordinator-applications",
    "people.application_review": "/dashboard/coordinator-applications",
    "organizations.directory": "/dashboard/organizations",
    "organizations.requests": "/dashboard/organization-requests",
    "organizations.memberships": "/dashboard/organization-memberships",
    "onboarding.consent_review": "/dashboard/volunteer-consents",
    "onboarding.settings": "/dashboard/onboarding-settings",
    "communication.announcements": "/dashboard/announcements",
    "communication.notifications": "/dashboard/notifications",
    "resources.browse": "/dashboard/resources",
    "testimonials.owner": "/dashboard/testimonials/mine",
    "testimonials.review": "/dashboard/testimonials",
    "feedback.submit": "/dashboard/feedback",
    "feedback.settings": "/dashboard/feedback-settings",
    "reports.overview": "/dashboard/reports",
    "reports.volunteers": "/dashboard/reports/volunteers",
    "reports.events": "/dashboard/reports/events",
    "reports.submissions": "/dashboard/reports/submissions",
    "admin.users": "/dashboard/users",
    "admin.roles": "/dashboard/roles-permissions",
    "admin.audit": "/dashboard/audit-logs",
    "assistant.chat": "/dashboard/assistant",
    "assistant.settings": "/dashboard/assistant-settings",
    "catalog.sdgs": "/dashboard/sdgs",
    "catalog.gnh_pillars": "/dashboard/gnh-pillars",
    "catalog.focus_areas": "/dashboard/focus-areas",
    "catalog.skills": "/dashboard/skills",
    "catalog.qualifications": "/dashboard/qualifications",
    "catalog.achievement_categories": "/dashboard/achievement-categories",
    "catalog.occupations": "/dashboard/occupations",
    "catalog.event_types": "/dashboard/event-types",
    "catalog.organization_types": "/dashboard/organization-types",
    "catalog.resource_categories": "/dashboard/resource-categories",
    "catalog.locations": "/dashboard/locations",
    "reports.schools": "/dashboard/reports/schools",
    "reports.skills": "/dashboard/reports/skills",
    "reports.consolidated": "/dashboard/reports/consolidated",
    "reports.system": "/dashboard/reports/system",
}

GUIDES = (
    Guide(
        "account.change_password",
        "Change your password",
        "Open Account settings, select Security, and find Change password. Enter your current password, your new password and confirmation, then select Change password. Use 12–128 characters and choose a different password from the current one. Changing the password signs you out on all devices; sign in again with the new password. Never share passwords in chat.",
        "security",
    ),
    Guide(
        "account.change_username",
        "Change your username",
        "Open Account settings and choose Change username. Enter an available username and select Save changes. The username can contain 3–100 ASCII letters, numbers, dots, underscores or hyphens. Availability is checked while typing; the server checks again when saving.",
        "username",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "account.change_email",
        "Change your sign-in email address",
        "Your sign-in email is shown in Account settings. Contact an administrator to change your sign-in email address.",
        "account",
    ),
    Guide(
        "profile.overview",
        "View your profile",
        "Open My profile to see your personal details, contact information, experience, Organization / Institution and available programme information. The sections and actions available depend on your account and permissions.",
        "profile",
        ("profile.read",),
    ),
    Guide(
        "profile.edit_name",
        "Edit your profile name",
        "Open My profile, select Edit name, change the relevant name fields and save your changes.",
        "identity",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "profile.edit_photo",
        "Change your profile photo",
        "Open My profile and select Change photo. Choose an image, review it and save your changes. You can also remove your existing photo. The photo action is available when your account has permission to upload files.",
        "photo",
        ("profile.read", "profile.update", "files.upload"),
    ),
    Guide(
        "profile.edit_personal",
        "Edit personal details, phone and address",
        "Open My profile. In Personal details, select Edit. Update your personal information, phone number or current address and save your changes. Location options depend on the selected country.",
        "personal",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "profile.edit_bio",
        "Edit your profile introduction",
        "Open My profile. In About me, select Edit, update your short introduction and save your changes.",
        "bio",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "profile.edit_experience",
        "Edit education and experience",
        "Open My profile. In Experience & education, select Edit. Update the available education, qualification or experience fields and save your changes.",
        "programme",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "dashboard.overview",
        "Use the VMIS dashboard",
        "Open Dashboard for a summary of your work. Volunteers can find open opportunities, "
        "upcoming registrations, service hours and their profile. Staff dashboard links "
        "depend on the signed-in account's assignments and permissions.",
        "dashboard.overview",
    ),
    Guide(
        "account.sign_in",
        "Sign in, verify email, or recover access",
        "Use your account credentials to sign in. If VMIS asks you to verify your email, "
        "enter the code emailed to the address you registered with. Check spam and the "
        "address shown on the screen, then use Resend when available. If you receive an "
        "account recovery email, open its link to set your password. Never share a code, "
        "password or recovery link in chat.",
        "account.sign_in",
    ),
    Guide(
        "onboarding.register",
        "Register as a volunteer or apply as a coordinator",
        "Choose Volunteer, Cluster Coordinator or Dzongkhag Coordinator on the registration "
        "page. Follow the prompts for account verification and personal details. "
        "Coordinator applicants select an Organization / Institution or Dzongkhag as "
        "appropriate and submit an application for review. If you already have an account, "
        "sign in and use My coordinator applications to apply where available.",
        "onboarding.register",
    ),
    Guide(
        "onboarding.participation",
        "Complete participation setup and submit guardian consent",
        "Open My profile to check your participation requirements, including profile "
        "details, email verification and any required affiliation. If consent is required, "
        "choose Manage consent, upload the signed document and check its review status. "
        "Follow any revision instructions before resubmitting. Event registration remains "
        "subject to your current eligibility and the event's requirements.",
        "onboarding.participation",
        permissions=("profile.read",),
    ),
    Guide(
        "profile.affiliations",
        "Join, manage or propose an Organization / Institution",
        "Open My Organizations / Institutions to review memberships and requests. Search "
        "for an existing Organization / Institution and request to join. If you cannot find "
        "it, use the proposal option where available and track the decision. For eligible "
        "active memberships, you can set a primary affiliation or leave using the "
        "membership actions.",
        "profile.affiliations",
        permissions=("profile.read",),
    ),
    Guide(
        "profile.portfolio",
        "View and update your private portfolio",
        "Open My profile to review personal details, education, programme information, "
        "Organizations / Institutions and participation. Use the edit action for the "
        "section you want to update. Use My Skills & Achievements to submit evidence for "
        "review.",
        "profile",
        permissions=("profile.read",),
    ),
    Guide(
        "portfolio.submit",
        "Submit or revise skills and achievements",
        "Open My Skills & Achievements and start a new record. Choose the appropriate skill "
        "or achievement category, enter the details and attach supporting evidence when "
        "requested. Submit it for review and check the status on the record. If changes are "
        "requested, read the reviewer comments, update the record and resubmit.",
        "portfolio.submit",
        permissions=("profile.read",),
    ),
    Guide(
        "portfolio.review",
        "Review volunteer skills and achievements",
        "Open Reviews & Requests, then Skills & Achievements. Filter the review queue by "
        "status and open a record within your scope. Check its details and attached "
        "evidence, then use the available decision action to approve, request revisions or "
        "reject. Include a reason where required.",
        "portfolio.review",
        any_permissions=("portfolio_records.read_all", "portfolio_records.read_scoped"),
    ),
    Guide(
        "portfolio.policy",
        "Configure skills and achievements review",
        "Open Portfolio Review Settings to review the current policy for skill and "
        "achievement submissions. With settings write access, use the available controls to "
        "adjust review behavior, limits and evidence requirements, then save. Use "
        "Achievement Categories to manage the category choices.",
        "portfolio.policy",
        permissions=("portfolio_records.settings.read",),
    ),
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
        "corresponding attendance decision.",
        "participation.credit",
        permissions=("hours.read",),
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
        "Change when event records are finalized",
        "Open Event Settings to turn automatic finalizing on or off and choose how many "
        "days after an event ends its records are locked, from 1 to 90 days. Events with "
        "attendance that still needs review are skipped until it is resolved.",
        "events.settings",
        permissions=("events.settings.read",),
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
    Guide(
        "people.volunteers",
        "Find volunteers in the directory",
        "Open People, then Volunteers. Search the directory and open a volunteer to see the "
        "profile and programme information available within your scope. Use the available "
        "filters to narrow your list. Personal records and evidence remain subject to "
        "record-level access.",
        "people.volunteers",
        any_permissions=("volunteers.read_all", "volunteers.read_scoped"),
    ),
    Guide(
        "people.shortlists",
        "Build and manage a volunteer shortlist",
        "Open Volunteer Shortlisting. Create or open a shortlist, set the relevant criteria "
        "and review matches within your scope. Use the candidate actions to add or update "
        "selections. To use Vimo, open the assistant and describe the volunteers you need. "
        "Choose or create a shortlist, review Vimo's criteria and preview the selection. "
        "Confirm to save the result, then view the roster or download the PDF in the chat.",
        "people.shortlists",
        version=2,
        any_permissions=("volunteers.read_all", "volunteers.read_scoped"),
    ),
    Guide(
        "people.coordinators",
        "View coordinator assignments and manage appointments",
        "Open People, then Coordinators to browse current assignments. Open an entry to "
        "review its details. Authorized users can appoint an eligible coordinator to an "
        "Organization / Institution or Dzongkhag or deactivate an assignment using the "
        "available actions.",
        "people.coordinators",
        permissions=("coordinators.assignments.read",),
    ),
    Guide(
        "people.public_profile",
        "Edit and submit a public coordinator profile",
        "If you hold an eligible active coordinator assignment, open My public coordinator "
        "profile. Review your assignments, edit public profile details, preview what "
        "visitors can see and submit your changes for review. Directory visibility depends "
        "on approval and a current eligible assignment.",
        "people.public_profile",
        permissions=("coordinators.assignments.read",),
    ),
    Guide(
        "people.public_directory",
        "Find a public coordinator",
        "Open the public Coordinators directory and browse the published profiles. Use the "
        "available filters to find an assignment or area and open a visible coordinator's "
        "profile.",
        "people.public_directory",
    ),
    Guide(
        "people.public_review",
        "Review public coordinator profiles",
        "Open Coordinators, then Public Profiles if that review option is available. Open a "
        "submitted profile, review the proposed public information and use the available "
        "approval or revision actions. Published visibility also depends on an active "
        "appointment.",
        "people.public_review",
        permissions=(
            "coordinators.assignments.read",
            "coordinators.assignments.manage",
        ),
    ),
    Guide(
        "people.coordinator_shortlists",
        "Create and manage coordinator shortlists",
        "Open Coordinators and use its shortlisting option if available. Open or create a "
        "shortlist, set the criteria and review candidates within your scope. Use the "
        "candidate actions to manage the selection.",
        "people.coordinators",
        permissions=("coordinators.assignments.read",),
    ),
    Guide(
        "people.applicant",
        "Apply for a coordinator role and track a decision",
        "Open My coordinator applications to start a Cluster Coordinator or Dzongkhag "
        "Coordinator application. Select the relevant Organization / Institution or "
        "Dzongkhag, complete the requirements and submit. Reopen your application to track "
        "its status or respond to a revision request.",
        "people.applicant",
    ),
    Guide(
        "people.application_review",
        "Review coordinator applications",
        "From Reviews & Requests, open Coordinator Applications and select a submission. "
        "Check the applicant, requested appointment and prerequisites. If you have decision "
        "access, use the available review action. Approval grants the associated role and "
        "assignment.",
        "people.application_review",
        permissions=("coordinators.applications.read_all",),
    ),
    Guide(
        "organizations.directory",
        "Find and manage Organizations / Institutions",
        "Open People, then Organizations / Institutions. Search, filter or open a record to "
        "review its type, location and details. Authorized managers can add or edit a "
        "record and change its status. Linked activity can restrict deletion.",
        "organizations.directory",
        permissions=("organizations.read",),
    ),
    Guide(
        "organizations.requests",
        "Review Organization / Institution proposals",
        "Open Reviews & Requests, then Organization / Institution Requests. Review the "
        "proposed name, location and supporting information. Use the available decision "
        "actions to resolve the request or request revisions. Approval resolves the "
        "Organization / Institution request. Coordinator appointment follows its own "
        "application process.",
        "organizations.requests",
        any_permissions=(
            "organizations.requests.read_all",
            "organizations.requests.read_scoped",
        ),
    ),
    Guide(
        "organizations.memberships",
        "Review Organization / Institution membership requests",
        "Open Membership Requests to find applicants within your current assignments. "
        "Review a request and use the available decision action. The applicant can track "
        "the decision under My Organizations / Institutions.",
        "organizations.memberships",
        permissions=("organizations.memberships.read_scoped",),
    ),
    Guide(
        "onboarding.consent_review",
        "Verify volunteer consent documents",
        "Open Reviews & Requests, then Consent Verification. Open a record in your scope "
        "and review its private supporting document. If you have review access, verify it, "
        "request revisions or reject using the available actions and record a reason when "
        "required.",
        "onboarding.consent_review",
        any_permissions=(
            "volunteers.consents.read_all",
            "volunteers.consents.read_scoped",
        ),
    ),
    Guide(
        "onboarding.settings",
        "Configure participation and onboarding requirements",
        "Open Onboarding Settings to review current account, participation, affiliation and "
        "consent rules. If you can manage settings, update the relevant policy fields and "
        "save. Requirements shown to applicants depend on the active policy.",
        "onboarding.settings",
        permissions=("onboarding.settings.read",),
    ),
    Guide(
        "communication.announcements",
        "Read announcements or publish an update",
        "Open Announcements to read published updates visible to you. If you can create "
        "announcements, choose New announcement, write the content and choose the audience "
        "and other available settings. Save as a draft or publish if your account has "
        "publishing access.",
        "communication.announcements",
    ),
    Guide(
        "communication.notifications",
        "Read notifications and set preferences",
        "Open the bell menu or Notifications to read updates and open linked records. Use "
        "the available read actions to clear unread indicators. Use notification "
        "preferences where available to control supported channels and notification "
        "categories.",
        "communication.notifications",
    ),
    Guide(
        "resources.browse",
        "Browse and download resources",
        "Open Resource Library. Search or filter by category, open a resource and use its "
        "download or external link. Visitors can use the public Resources page to find "
        "resources that are active and marked public.",
        "resources.browse",
    ),
    Guide(
        "resources.manage",
        "Add, update or archive resources",
        "Open Resource Library and use the management actions available to you. Choose a "
        "category, enter the resource details and attach a file or add an external link. "
        "Set the visibility and status before saving. Active public resources can appear on "
        "the public site.",
        "resources.browse",
        any_permissions=("resources.create", "resources.update", "resources.archive"),
    ),
    Guide(
        "testimonials.owner",
        "Submit or withdraw a testimonial",
        "Open Testimonials to see your submissions. Use the available creation action to "
        "share a story, then check its review and publication status. Use Withdraw for an "
        "eligible submission you no longer want published or considered.",
        "testimonials.owner",
        permissions=("testimonials.read_own",),
    ),
    Guide(
        "testimonials.review",
        "Review and publish testimonials",
        "Open Testimonials and filter the review list by status. Review the story and "
        "author consent details. Use the available actions to approve, reject, publish or "
        "withdraw as appropriate. Only eligible published stories appear publicly.",
        "testimonials.review",
        permissions=("testimonials.read_all",),
    ),
    Guide(
        "feedback.submit",
        "Send overall feedback about VMIS",
        "Open Feedback and fill in the currently published form. Answer required questions "
        "and submit. Reopen Feedback to see your own submission history. Event-specific "
        "feedback is completed from My Participation after eligible attendance.",
        "feedback.submit",
        permissions=("feedback.submit",),
    ),
    Guide(
        "feedback.review",
        "Analyze and export overall VMIS feedback",
        "Open Feedback and use Summary for aggregate results, Question for answers grouped "
        "by question, or Individual to inspect submissions. Apply the available filters. "
        "Use the export action if your account has export access.",
        "feedback.submit",
        permissions=("feedback.view",),
    ),
    Guide(
        "feedback.settings",
        "Edit and publish the overall feedback form",
        "Open Feedback Settings. Edit the draft form, choose question types and required "
        "answers, then publish when ready. Published versions preserve the questions "
        "associated with earlier submissions.",
        "feedback.settings",
        permissions=("feedback.settings.manage",),
    ),
    Guide(
        "reports.overview",
        "Use role-based reporting dashboards",
        "Open Reports Overview. Available views depend on your role and assignment, such as "
        "Volunteer Reports, Event & Activity Reports, School & Institution, Skills, "
        "Dzongkhags, Clusters, Consolidated, Submissions or System. Use available filters "
        "before exporting. Event Reports under Manage Events contains the submitted event "
        "narratives.",
        "reports.overview",
        permissions=("reports.read",),
    ),
    Guide(
        "reports.volunteers",
        "Find volunteer and participation report data",
        "Open Volunteer Reports and apply the available scope, search and date filters. "
        "Open the related report views for event activity, Organizations / Institutions, or "
        "skills. Export the filtered results when the selected view supports it.",
        "reports.volunteers",
        permissions=("reports.read",),
    ),
    Guide(
        "reports.events",
        "Review event activity and attendance reporting",
        "Open Event & Activity Reports to review event and attendance data for your scope. "
        "Apply the available event, location and date filters and use the available export. "
        "For the written narrative report of a single event, open its Report tab from "
        "Manage Events.",
        "reports.events",
        permissions=("reports.read",),
    ),
    Guide(
        "reports.submissions",
        "Track report submissions and decisions",
        "Administrators can use Cluster & Dzongkhag Reports to switch between review "
        "queues. Cluster reports go to Dzongkhag review first. An authorized Dzongkhag "
        "reviewer can return a report with a reason or forward it to the Administrator, who "
        "can approve or return it. Coordinators track their own submissions and returned "
        "reports in My Reports.",
        "reports.submissions",
        permissions=("reports.read",),
    ),
    Guide(
        "admin.users",
        "Invite and administer user accounts",
        "Open Users and search or filter the list. Open an account for its details and "
        "assigned roles. Administrators with the relevant actions can invite a user, resend "
        "an invitation, change status or manage role assignments. Account deletion and "
        "protected roles have additional restrictions.",
        "admin.users",
        permissions=("users.read",),
    ),
    Guide(
        "admin.roles",
        "Manage roles and permissions",
        "Open Roles & Permissions, select a role and inspect its grants. If you can manage "
        "roles, create or edit an eligible role and save the required permissions. System "
        "roles have extra protections. Assigned role and record scope still determine what "
        "a user can access.",
        "admin.roles",
        permissions=("roles.read",),
    ),
    Guide(
        "admin.audit",
        "Search and export audit logs",
        "Open Audit Logs and apply the available actor, action and date filters. Open a "
        "result to inspect its details. Use CSV export when available. The log shows "
        "recorded audit events within your access.",
        "admin.audit",
        permissions=("audit_logs.read",),
    ),
    Guide(
        "assistant.chat",
        "Use Ask Vimo and return to a conversation",
        "Open Ask Vimo and ask a specific question about VMIS. Vimo can cite relevant "
        "platform guides and the pages they describe. Use chat history to reopen your own "
        "conversations, or start a new chat for a separate topic. To shortlist volunteers, "
        "describe who you need and choose a shortlist when Vimo asks. "
        "Keep passwords and verification codes out of chat.",
        "assistant.chat",
        version=2,
    ),
    Guide(
        "assistant.settings",
        "Configure the Vimo chat provider",
        "Open Assistant Settings to see the current provider and model options. With "
        "settings write access, choose an available provider and model that supports tools, "
        "supply the required configuration securely and save. Guidance and shortlisting "
        "apply the signed-in user's current permissions.",
        "assistant.settings",
        permissions=("assistant.settings.read",),
        version=2,
    ),
    Guide(
        "catalog.sdgs",
        "Manage Sustainable Development Goals",
        "Open Categories & Frameworks, then Sustainable Development Goals. Set the SDG name "
        "and details used when aligning events with development goals. Search or filter "
        "existing entries. Use the create or edit actions if your account has access.",
        "catalog.sdgs",
        permissions=("sdgs.read",),
    ),
    Guide(
        "catalog.gnh_pillars",
        "Manage GNH Pillars",
        "Open Categories & Frameworks, then GNH Pillars. Maintain the Gross National "
        "Happiness pillars available for event alignment. Search or filter existing "
        "entries. Use the create or edit actions if your account has access.",
        "catalog.gnh_pillars",
        permissions=("gnh_pillars.read",),
    ),
    Guide(
        "catalog.focus_areas",
        "Manage Focus Areas",
        "Open Categories & Frameworks, then Focus Areas. Maintain the programme focus areas "
        "that event organizers select. Search or filter existing entries. Use the create or "
        "edit actions if your account has access.",
        "catalog.focus_areas",
        permissions=("focus_areas.read",),
    ),
    Guide(
        "catalog.skills",
        "Manage Skills",
        "Open Categories & Frameworks, then Skills. Maintain standardized skills for "
        "volunteer records and event requirements. Search or filter existing entries. Use "
        "the create or edit actions if your account has access.",
        "catalog.skills",
        permissions=("skills.read",),
    ),
    Guide(
        "catalog.qualifications",
        "Manage Qualifications",
        "Open Categories & Frameworks, then Qualifications. Maintain the qualification "
        "choices offered in relevant profile and registration fields. Search or filter "
        "existing entries. Use the create or edit actions if your account has access.",
        "catalog.qualifications",
        permissions=("qualifications.read",),
    ),
    Guide(
        "catalog.achievement_categories",
        "Manage Achievement Categories",
        "Open Categories & Frameworks, then Achievement Categories. Manage the categories "
        "available when volunteers submit achievement evidence. Search or filter existing "
        "entries. Use the create or edit actions if your account has access.",
        "catalog.achievement_categories",
        permissions=("achievement_categories.manage",),
    ),
    Guide(
        "catalog.occupations",
        "Manage Occupations",
        "Open Categories & Frameworks, then Occupations. Maintain the occupation choices "
        "shown in profile and onboarding forms. Search or filter existing entries. Use the "
        "create or edit actions if your account has access.",
        "catalog.occupations",
        permissions=("occupations.read",),
    ),
    Guide(
        "catalog.event_types",
        "Manage Event Types",
        "Open Categories & Frameworks, then Event Types. Maintain the event categories used "
        "by event creators and event filters. Search or filter existing entries. Use the "
        "create or edit actions if your account has access.",
        "catalog.event_types",
        permissions=("event_types.read",),
    ),
    Guide(
        "catalog.organization_types",
        "Manage Organization / Institution Types",
        "Open Categories & Frameworks, then Organization / Institution Types. Maintain the "
        "classifications used for Organizations / Institutions. Search or filter existing "
        "entries. Use the create or edit actions if your account has access.",
        "catalog.organization_types",
        permissions=("organizations.types.manage",),
    ),
    Guide(
        "catalog.resource_categories",
        "Manage Resource Categories",
        "Open Categories & Frameworks, then Resource Categories. Maintain the category "
        "choices displayed in the Resource Library. Search or filter existing entries. Use "
        "the create or edit actions if your account has access.",
        "catalog.resource_categories",
        permissions=("resource_categories.read",),
    ),
    Guide(
        "catalog.locations",
        "Manage countries, location types and geographic hierarchy",
        "Open Locations under Categories & Frameworks. Browse the hierarchy and expand "
        "areas to see their children. Authorized managers can configure countries, location "
        "types, allowed parent relationships and area records. Review linked records and "
        "downstream impact before moving, deactivating or deleting a location.",
        "catalog.locations",
        permissions=("locations.read",),
    ),
    Guide(
        "reports.schools",
        "Compare School and Institution reports",
        "Open School Reports or School & Institution Reports, depending on your role. Apply "
        "the available Organization / Institution and date filters. Attendance rates use "
        "verified present registrations divided by registered volunteers. Use the export "
        "for the current filters if available.",
        "reports.schools",
        permissions=("reports.read",),
    ),
    Guide(
        "reports.skills",
        "Report on approved skills, achievements and issued certificates",
        "Open Skills & Achievements under Reports. Apply the available filters to explore "
        "approved, verification-required portfolio records and issued, non-revoked event "
        "certificates. Portfolio records use their earned date, while certificates use the "
        "event date.",
        "reports.skills",
        permissions=("reports.read",),
    ),
    Guide(
        "reports.areas",
        "View Dzongkhag and Cluster report breakdowns",
        "Open Reports Overview and choose the Dzongkhag or Cluster breakdown available to "
        "your role. Use the filters to compare activity within your allowed locations and "
        "open related reports.",
        "reports.overview",
        permissions=("reports.read",),
    ),
    Guide(
        "reports.consolidated",
        "Prepare a consolidated Dzongkhag report",
        "As an authorized Dzongkhag Coordinator, open My Reports and use the consolidated "
        "report editor. Choose a period and include eligible Cluster reports that have "
        "progressed beyond Dzongkhag review. Describe activities, outcomes, challenges and "
        "recommendations. Save a draft or submit, and reopen returned reports to address "
        "reviewer comments.",
        "reports.consolidated",
        permissions=("reports.read",),
    ),
    Guide(
        "reports.system",
        "Create and export a System Report",
        "If System Reports is available for your administrative role, open it from Reports. "
        "Generate a report using the available filters, save the data snapshot with your "
        "conclusions and export it as DOCX, Excel or PDF.",
        "reports.system",
        permissions=("reports.read",),
    ),
    Guide(
        "events.withdraw_publication",
        "Unpublish or delete an event without protected history",
        "Open Manage Events and use the event's available actions. A draft can be deleted "
        "with the appropriate access. Published event actions depend on status, review and "
        "history. Registration history, including withdrawals, and records such as "
        "feedback, reports, service hours or certificates can block deletion and "
        "unpublishing. To call off a published event with participant history, use Cancel "
        "if available.",
        "events.browse",
        permissions=("events.read",),
        any_permissions=("events.delete", "events.publish"),
    ),
    Guide(
        "events.close_registration",
        "Close or reopen event registration",
        "Open Manage Events, open the upcoming published event's actions and choose Close "
        "registration. New volunteers can no longer register; everyone already registered "
        "keeps their place and the waitlist stays. Choose Reopen registration to restore "
        "the original deadline while it is still ahead. To set a different deadline, edit "
        "the event. Events can start later the same day, at least 30 minutes after "
        "publishing.",
        "events.browse",
        permissions=("events.read", "events.update"),
    ),
)
