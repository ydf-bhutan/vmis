"""Catalogs, programme reports and event changes."""

from app.modules.assistant.guidance.guides.guide import Guide

GUIDES = (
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
