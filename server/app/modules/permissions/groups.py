"""Assignable permissions, grouped in display order, and the operations each authorizes.

Each entry is (name, description, operation patterns). The role editor shows the name
and description; the patterns decide what the permission allows.
"""

GROUPS: dict[str, dict[str, tuple[str, str, str]]] = {
    "Accounts": {
        "accounts.view": (
            "View user accounts",
            "See user accounts and their details. Does not allow editing them.",
            "users.read",
        ),
        "accounts.manage": (
            "Create and update user accounts",
            "Invite users, edit account details, resend invitations and send password recovery links.",
            "users.create users.update users.resend_invitation users.send_recovery_link",
        ),
        "accounts.status": (
            "Activate and deactivate accounts",
            "Allow an account to sign in, or stop it from signing in.",
            "users.activate users.deactivate",
        ),
        "accounts.delete": (
            "Delete user accounts",
            "Remove user accounts while keeping their history.",
            "users.delete",
        ),
        "account.self_service": (
            "Manage own profile",
            "View and update the user's own personal profile only.",
            "profile.read profile.update",
        ),
    },
    "Roles & permissions": {
        "access.view": (
            "View roles and permissions",
            "See roles, the permissions they include and the full permission list.",
            "roles.read permissions.read",
        ),
        "access.manage": (
            "Manage roles and their permissions",
            "Create, edit, activate and delete roles, and choose what each role can do. This can grant any access.",
            "roles.create roles.update roles.delete permissions.update",
        ),
        "access.assign": (
            "Assign roles to accounts",
            "Give an available role to a user account. Does not allow changing the role itself.",
            "roles.assign",
        ),
    },
    "Organizations / Institutions": {
        "organizations.view": (
            "View all Organizations / Institutions",
            "See every Organization / Institution, including suspended ones.",
            "organizations.read",
        ),
        "organizations.manage": (
            "Manage Organizations / Institutions system-wide",
            "Add, edit, activate, suspend and delete any Organization / Institution.",
            "organizations.create organizations.update organizations.activate organizations.suspend organizations.delete",
        ),
        "organizations.scoped": (
            "Manage assigned Organizations / Institutions",
            "View and edit only the Organizations / Institutions the coordinator is assigned to.",
            "organizations.read_scoped organizations.update_scoped",
        ),
        "organizations.proposals_admin": (
            "Review all Organization / Institution proposals",
            "See registration proposals from every area. Also select the assigned proposals permission to approve or reject them.",
            "organizations.requests.read_all organizations.requests.review",
        ),
        "organizations.proposals_scoped": (
            "Review assigned Organization / Institution proposals",
            "Approve, reject or return registration proposals from the coordinator's assigned areas.",
            "organizations.requests.read_scoped organizations.requests.approve organizations.requests.reject organizations.requests.request_revision",
        ),
        "organizations.members_admin": (
            "Manage all Organization / Institution memberships",
            "See membership requests for all Organizations / Institutions. Also select the assigned memberships permission to approve or reject them.",
            "organizations.memberships.manage",
        ),
        "organizations.members_scoped": (
            "Review memberships in assigned Organizations / Institutions",
            "Approve, reject or return membership requests for the coordinator's assigned Organizations / Institutions.",
            "organizations.memberships.read_scoped organizations.memberships.review",
        ),
    },
    "Volunteers": {
        "volunteers.view_all": (
            "View all volunteer profiles",
            "See volunteer profile summaries from every area.",
            "volunteers.read_all",
        ),
        "volunteers.view_scoped": (
            "View assigned volunteer profiles",
            "See volunteer profile summaries within the coordinator's assignment only.",
            "volunteers.read_scoped",
        ),
        "volunteers.applications_review": (
            "Review volunteer applications",
            "Approve or reject applications to become a volunteer.",
            "volunteers.applications_review",
        ),
        "consent.review_all": (
            "Review guardian consent system-wide",
            "See guardian consent forms from every area. Also select the assigned areas permission to verify or reject them.",
            "volunteers.consents.read_all volunteers.consents.admin_override",
        ),
        "consent.review_scoped": (
            "Review guardian consent in assigned areas",
            "Verify, reject or return guardian consent forms from the coordinator's assigned areas.",
            "volunteers.consents.read_scoped volunteers.consents.verify volunteers.consents.request_revision volunteers.consents.reject",
        ),
        "portfolio.review_all": (
            "Review skills and achievements system-wide",
            "Review skills and achievements submitted by any volunteer or coordinator, except the user's own.",
            "portfolio_records.read_all portfolio_records.review_all",
        ),
        "portfolio.review_scoped": (
            "Review skills and achievements for assigned volunteers",
            "Review skills and achievements only from volunteers within the coordinator's assignment.",
            "portfolio_records.read_scoped portfolio_records.review_scoped",
        ),
    },
    "Coordinators": {
        "coordinators.review": (
            "Review coordinator applications",
            "Approve, reject or return coordinator applications. Approval assigns the coordinator role and area.",
            "coordinators.applications.read_all coordinators.applications.approve coordinators.applications.reject coordinators.applications.request_revision",
        ),
        "coordinators.assignments_view": (
            "View coordinator assignments",
            "See current and past coordinator assignments in every area.",
            "coordinators.assignments.read",
        ),
        "coordinators.assignments_view_scoped": (
            "View Cluster Coordinators in assigned Dzongkhags",
            "See current Cluster Coordinators only within the coordinator's assigned Dzongkhags.",
            "coordinators.assignments.read_scoped",
        ),
        "coordinators.assignments_edit": (
            "Appoint and reassign coordinators",
            "Appoint coordinators, change their assigned areas and end their assignments.",
            "coordinators.assignments.manage",
        ),
    },
    "Events": {
        "events.browse": (
            "Discover events",
            "Find events and see their details. Does not include registering.",
            "activities.read",
        ),
        "events.participate": (
            "Register for and withdraw from events",
            "Register for eligible events, withdraw and see the user's own service hours.",
            "registrations.create registrations.cancel hours.read",
        ),
        "events.organize": (
            "View, create and edit managed events",
            "Create event drafts and edit events the user manages.",
            "events.read events.create events.update",
        ),
        "events.release": (
            "Publish managed events",
            "Publish events, or submit them for approval where approval is required.",
            "events.publish",
        ),
        "events.lifecycle": (
            "Cancel and delete managed events",
            "Cancel published events with a reason and delete drafts that were never submitted.",
            "events.cancel events.delete",
        ),
        "events.review": (
            "Approve event submissions",
            "Approve or reject events submitted for approval.",
            "events.approve",
        ),
        "events.coordinators": (
            "Manage event coordinators",
            "Choose which coordinators contribute to events within the user's scope.",
            "events.coordinators",
        ),
        "events.attendance": (
            "Manage attendance, finalize records and verify service hours",
            "See participants, mark attendance, verify service hours and lock records for completed events.",
            "registrations.read checkins.record events.archive hours.verify",
        ),
        "events.administer": (
            "Manage events across all audiences",
            "Extend the role's other event permissions to events from every organizer and area.",
            "events.manage_all",
        ),
    },
    "Reports": {
        "reports.view": (
            "View reports",
            "See operational reports, such as event and participation reports.",
            "reports.read",
        ),
        "reports.cluster": (
            "Submit cluster programme reports",
            "Prepare and submit reports for the coordinator's assigned cluster.",
            "reports.submit_cluster",
        ),
        "reports.district": (
            "Submit Dzongkhag programme reports",
            "Prepare and submit reports for the coordinator's assigned Dzongkhag.",
            "reports.submit_district",
        ),
        "reports.district_inbox": (
            "Review and forward cluster programme reports",
            "Read cluster reports sent to an assigned Dzongkhag and forward them to administrators.",
            "reports.receive_district reports.forward",
        ),
        "reports.admin_inbox": (
            "View submitted programme reports",
            "Read the programme reports submitted to administrators.",
            "reports.receive_all",
        ),
        "reports.routing": (
            "Manage programme report routing",
            "Choose who receives submitted programme reports.",
            "reports.configure_routing",
        ),
    },
    "Certificates": {
        "certificates.view": (
            "View certificate templates",
            "See saved certificate templates.",
            "certificate_templates.read",
        ),
        "certificates.manage": (
            "Manage certificate templates",
            "Create templates, choose the one used for future event certificates and delete unused ones.",
            "certificate_templates.create certificate_templates.activate certificate_templates.delete",
        ),
        "certificates.review_events": (
            "Review event certificate requests",
            "Approve or reject certificate requests for events, and retry failed ones.",
            "certificates.review_events",
        ),
        "certificates.issue_events": (
            "Issue event certificates directly",
            "Issue certificates for completed events the user manages, without requesting approval.",
            "certificates.issue_events",
        ),
        "certificates.revoke": (
            "Revoke issued certificates",
            "Withdraw any issued event or badge certificate with a recorded reason.",
            "certificates.revoke",
        ),
    },
    "Resources & files": {
        "resources.view": (
            "View managed resources",
            "See all Resource Library items, including drafts and archived ones.",
            "resources.read",
        ),
        "resources.manage": (
            "Create and maintain resources",
            "Add, edit, archive and restore Resource Library items, and choose who can read them.",
            "resources.read resources.create resources.update resources.archive",
        ),
        "resources.delete": (
            "Delete resources",
            "Remove items from the Resource Library while keeping their audit records.",
            "resources.delete",
        ),
        "files.own": (
            "Upload and manage own files",
            "Upload files, download them and delete the user's own unused files.",
            "files.upload files.view_own files.delete_own",
        ),
        "files.admin": (
            "View and manage files system-wide",
            "Open any user's private files, purge deleted files and check storage health.",
            "files.view_all files.manage",
        ),
    },
    "Communication": {
        "announcements.view": (
            "View managed announcements",
            "See announcement history, including drafts and archived announcements.",
            "announcements.read",
        ),
        "announcements.manage": (
            "Create and publish announcements",
            "Create, edit, schedule, publish, archive and delete announcements.",
            "announcements.*",
        ),
        "testimonials.submit": (
            "Manage own testimonials",
            "Write, view, withdraw and delete the user's own testimonials.",
            "testimonials.*_own",
        ),
        "testimonials.moderate": (
            "Review and publish testimonials",
            "Add testimonials, publish or reject submissions and remove published ones.",
            "testimonials.*",
        ),
        "feedback.participate": (
            "Submit and remove own feedback",
            "Answer the VMIS feedback form and delete the user's own responses.",
            "feedback.submit feedback.delete_own",
        ),
        "communication.manage": (
            "Manage feedback, email and notifications",
            "Read, export and delete feedback, edit the feedback form, send notifications and manage queued emails.",
            "feedback.* emails.* notifications.*",
        ),
    },
    "Vimo assistant": {
        "assistant.guidance.use": (
            "Use Vimo platform guidance",
            "Ask Vimo how to use the parts of VMIS the user can access.",
            "assistant.guidance.use",
        ),
        "assistant.personal.use": (
            "Use Vimo personal assistance",
            "Ask Vimo about the user's own events, service hours, certificates and announcements.",
            "assistant.personal.use",
        ),
        "assistant.coordination.use": (
            "Use Vimo event coordination",
            "Ask Vimo about attendance, feedback and reports for events the user can already manage.",
            "assistant.coordination.use",
        ),
        "assistant.reporting.use": (
            "Use Vimo reporting",
            "Ask Vimo for report figures or a draft overview, within the user's existing report access.",
            "assistant.reporting.use",
        ),
        "assistant.actions.use": (
            "Confirm changes proposed by Vimo",
            "Let Vimo prepare changes, such as event registrations, that run only after the user confirms them.",
            "assistant.actions.use",
        ),
    },
    "Categories & locations": {
        "catalogs.view": (
            "View categories and frameworks",
            "See skills, qualifications, event types, focus areas, SDGs, GNH pillars and other lists used in forms.",
            "qualifications.read resource_categories.read sdgs.read event_types.read skills.read badge_rules.read occupations.read gnh_pillars.read focus_areas.read locations.read",
        ),
        "catalogs.manage": (
            "Manage categories and frameworks",
            "Add, edit and remove skills, qualifications, event types, Organization / Institution types and other lists.",
            "qualifications.* resource_categories.* sdgs.* event_types.* skills.* badge_rules.* occupations.* gnh_pillars.* focus_areas.* organizations.types.* achievement_categories.manage",
        ),
        "geography.manage": (
            "Manage countries and locations",
            "Add, edit and remove countries, Dzongkhags and other locations.",
            "locations.*",
        ),
    },
    "System & audit logs": {
        "system.configure": (
            "Manage programme and assistant settings",
            "Change onboarding, event, skill review and Vimo settings for the whole platform.",
            "onboarding.settings.* portfolio_records.settings.* assistant.settings.* events.settings.*",
        ),
        "email_delivery.manage": (
            "Manage email delivery settings",
            "Change the email server, sender details and sending limits for the whole platform.",
            "email_delivery.manage",
        ),
        "audit.view": (
            "View audit logs",
            "See who did what in VMIS, and when.",
            "audit_logs.read",
        ),
        "audit_logs.export": (
            "Export audit logs",
            "Download audit records. Also select View audit logs.",
            "audit_logs.export",
        ),
        "audit_logs.retention.manage": (
            "Manage audit log retention",
            "Choose how long audit logs are kept and schedule their deletion.",
            "audit_logs.retention.manage",
        ),
    },
}
