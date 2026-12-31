"""Assignable permissions, grouped in display order, and the operations each authorizes.

Each entry is (name, description, operation patterns) with an optional SENSITIVE mark.
The role editor shows the name and description; the patterns decide what is allowed.

- One permission is one job, and works without ticking another one.
- Changing what a permission allows needs a new code and a migration, so that no
  existing role gains access unnoticed.
"""

SENSITIVE = True
# Pages that attach a file also need the person's own uploads.
OWN_FILES = "files.upload files.view_own files.delete_own"

GROUPS: dict[str, dict[str, tuple[str, str, str] | tuple[str, str, str, bool]]] = {
    "Personal use": {
        "personal.use": (
            "Use personal features",
            "Manage their own profile and files, browse events and send feedback. Most roles need this.",
            f"profile.read profile.update activities.read feedback.submit feedback.delete_own {OWN_FILES}",
        ),
        "portfolio.add_own": (
            "Add their own skills and achievements",
            "List their skills and achievements on their profile, and send them for review.",
            f"portfolio_records.manage_own {OWN_FILES}",
        ),
        "events.take_part": (
            "Take part in events",
            "Register for events, see their own service hours and write testimonials.",
            "activities.read registrations.create registrations.cancel hours.read testimonials.*_own",
        ),
        "vimo.use": (
            "Use Vimo",
            "Ask Vimo for help, and confirm changes it prepares for them.",
            "assistant.guidance.use assistant.personal.use assistant.actions.use",
        ),
        "vimo.staff": (
            "Use Vimo for staff work",
            "Ask Vimo about events and reports they can already open.",
            "assistant.coordination.use assistant.reporting.use",
        ),
    },
    "Users and roles": {
        "accounts.view": (
            "View user accounts",
            "See accounts and their details. Coordinators see only people in their assigned areas.",
            "users.read",
        ),
        "accounts.administer": (
            "Manage user accounts",
            "Invite, edit, activate and deactivate accounts, and choose their role. They cannot give anyone more access than they have.",
            "users.read users.create users.update users.resend_invitation users.send_recovery_link users.activate users.deactivate roles.assign roles.read permissions.read",
            SENSITIVE,
        ),
        "accounts.remove": (
            "Delete user accounts",
            "View accounts and remove them while keeping their history.",
            "users.read users.delete",
            SENSITIVE,
        ),
        "access.administer": (
            "Manage roles and permissions",
            "Create roles and choose what each role can do, within their own access.",
            "roles.read roles.create roles.update roles.delete permissions.read permissions.update",
            SENSITIVE,
        ),
    },
    "Organizations / Institutions": {
        "organizations.view": (
            "View all Organizations / Institutions",
            "See every Organization / Institution, including suspended ones.",
            "organizations.read",
        ),
        "organizations.manage_all": (
            "Manage all Organizations / Institutions",
            "Add, edit, suspend and delete any Organization / Institution, and review its members.",
            "organizations.read organizations.create organizations.update organizations.activate organizations.suspend organizations.delete organizations.memberships.*",
        ),
        "organizations.manage_assigned": (
            "Manage assigned Organizations / Institutions",
            "Edit the Organizations / Institutions they are assigned to, and review their members.",
            "organizations.read_scoped organizations.update_scoped organizations.memberships.read_scoped organizations.memberships.review",
        ),
        "organizations.requests_all": (
            "Review all new Organization / Institution requests",
            "Approve, reject or return requests from every area.",
            "organizations.requests.read_all organizations.requests.review organizations.requests.approve organizations.requests.reject organizations.requests.request_revision",
        ),
        "organizations.requests_assigned": (
            "Review assigned Organization / Institution requests",
            "Approve, reject or return requests from their assigned areas, while area review is on in Onboarding settings.",
            "organizations.requests.read_scoped organizations.requests.approve organizations.requests.reject organizations.requests.request_revision",
        ),
    },
    "Volunteers": {
        "volunteers.view_all": (
            "View all volunteers",
            "See volunteer profiles from every area.",
            "volunteers.read_all hours.read_others",
        ),
        "volunteers.view_scoped": (
            "View assigned volunteers",
            "See volunteer profiles from their assigned areas.",
            "volunteers.read_scoped hours.read_others",
        ),
        "volunteers.applications_review": (
            "Review volunteer applications",
            "Approve or reject people who apply to volunteer.",
            "volunteers.applications_review",
        ),
        "consent.manage_all": (
            "Review all guardian consent forms",
            "Check, approve, reject or return consent forms from every area.",
            "volunteers.consents.read_all volunteers.consents.admin_override volunteers.consents.verify volunteers.consents.request_revision volunteers.consents.reject",
            SENSITIVE,
        ),
        "consent.review_scoped": (
            "Review assigned guardian consent forms",
            "Check, approve, reject or return consent forms from their assigned areas.",
            "volunteers.consents.read_scoped volunteers.consents.verify volunteers.consents.request_revision volunteers.consents.reject",
            SENSITIVE,
        ),
        "portfolio.review_all": (
            "Review all skills and achievements",
            "Approve or return entries from anyone except themselves.",
            "portfolio_records.read_all portfolio_records.review_all",
        ),
        "portfolio.review_scoped": (
            "Review assigned skills and achievements",
            "Approve or return entries from their assigned volunteers.",
            "portfolio_records.read_scoped portfolio_records.review_scoped",
        ),
    },
    "Coordinators": {
        "coordinators.assignments_view": (
            "View all coordinators",
            "See current and past coordinators in every area.",
            "coordinators.assignments.read hours.read_others",
        ),
        "coordinators.assignments_view_scoped": (
            "View assigned Cluster Coordinators",
            "See Cluster Coordinators in their assigned Dzongkhags.",
            "coordinators.assignments.read_scoped hours.read_others",
        ),
        "coordinators.administer": (
            "Manage coordinators",
            "Review applications, appoint coordinators, change their areas and end their assignments.",
            "coordinators.applications.* coordinators.assignments.read coordinators.assignments.manage hours.read_others",
            SENSITIVE,
        ),
    },
    "Events": {
        "events.view": (
            "View events",
            "See the events they help manage, without changing them.",
            "events.read",
        ),
        "events.run": (
            "Create and run events",
            "Create, edit and publish events, mark attendance and confirm service hours.",
            f"events.read events.create events.update events.publish events.archive registrations.read checkins.record hours.verify {OWN_FILES}",
        ),
        "events.withdraw": (
            "Cancel and delete events",
            "Cancel published events and delete drafts.",
            "events.read events.cancel events.delete",
        ),
        "events.approvals": (
            "Approve events",
            "Approve or reject events sent for approval.",
            "events.read events.approve",
        ),
        "events.choose_coordinators": (
            "Choose event coordinators",
            "Choose which coordinators help with an event.",
            "events.read events.coordinators",
        ),
        "events.all_areas": (
            "Work with events from all areas",
            "See events from every area, and use their other event permissions on them.",
            "events.read events.manage_all",
            SENSITIVE,
        ),
    },
    "Certificates": {
        "certificates.templates": (
            "Manage certificate templates",
            "Create templates and choose which one is used.",
            "certificate_templates.*",
        ),
        "certificates.approvals": (
            "Approve and revoke certificates",
            "Approve or reject requests, and withdraw certificates. People who also run events can issue theirs without a request.",
            "certificates.review_events certificates.issue_events certificates.revoke",
        ),
    },
    "Reports": {
        "reports.view": (
            "View reports",
            "See reports for the areas they coordinate. Other roles must also be able to view all volunteers and work with events from all areas.",
            "reports.read",
        ),
        "reports.prepare": (
            "Submit coordinator reports",
            "Prepare reports for their assignment and forward them. Works only for coordinators.",
            "reports.submit_cluster reports.submit_district reports.receive_district reports.forward",
        ),
        "reports.administer": (
            "Manage submitted reports",
            "Read submitted reports and choose who receives them. Works only for Administrators.",
            "reports.receive_all reports.configure_routing",
        ),
    },
    "Content": {
        "resources.administer": (
            "Manage resources",
            "Add, edit, archive and delete Resource Library items, and choose who can read them.",
            f"resources.* {OWN_FILES}",
        ),
        "knowledge.administer": (
            "Manage the knowledge base",
            "Add, publish, archive and delete the documents Vimo answers from, and choose who gets answers from them.",
            f"knowledge.* {OWN_FILES}",
            SENSITIVE,
        ),
        "announcements.administer": (
            "Manage announcements",
            "Write, schedule, publish and delete announcements.",
            f"announcements.* {OWN_FILES}",
        ),
        "testimonials.moderate": (
            "Manage testimonials",
            "Add testimonials, and publish, reject or remove them.",
            "testimonials.*",
        ),
        "feedback.administer": (
            "Manage feedback",
            "Read, export and delete feedback, and edit the feedback form.",
            "feedback.*",
        ),
    },
    "Lists and locations": {
        "catalogs.view": (
            "View lists and locations",
            "See the skills, event types, locations and other lists used in forms.",
            "qualifications.read resource_categories.read sdgs.read event_types.read skills.read badge_rules.read occupations.read gnh_pillars.read focus_areas.read locations.read",
        ),
        "catalogs.administer": (
            "Manage lists and locations",
            "Add, edit and remove items in those lists.",
            f"qualifications.* resource_categories.* sdgs.* event_types.* skills.* badge_rules.* occupations.* gnh_pillars.* focus_areas.* organizations.types.* achievement_categories.manage locations.* {OWN_FILES}",
        ),
    },
    "System": {
        "system.configure": (
            "Change programme settings",
            "Change onboarding, event, skill review and Vimo settings for the whole platform.",
            "onboarding.settings.* portfolio_records.settings.* assistant.settings.* events.settings.*",
            SENSITIVE,
        ),
        "communication.administer": (
            "Manage email and notifications",
            "Change email settings, retry failed emails and send notifications.",
            "email_delivery.manage emails.* notifications.*",
            SENSITIVE,
        ),
        "files.admin": (
            "Open all private files",
            "Open anyone's private files and remove deleted ones.",
            "files.view_all files.manage",
            SENSITIVE,
        ),
        "audit.review": (
            "View audit logs",
            "See and download the record of who did what.",
            "audit_logs.read audit_logs.export",
            SENSITIVE,
        ),
        "audit_logs.retention.manage": (
            "Manage audit log storage",
            "Choose how long audit logs are kept before they are deleted.",
            "audit_logs.retention.manage",
            SENSITIVE,
        ),
    },
}
