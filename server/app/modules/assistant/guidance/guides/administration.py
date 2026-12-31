"""Reports, administration and the assistant."""

from app.modules.assistant.guidance.guides.guide import Guide

GUIDES = (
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
        "conversations, or start a new chat for a separate topic. When Vimo offers a "
        "change, review the card and select its button to confirm, or Cancel to leave "
        "everything as it is. Keep passwords and verification codes out of chat.",
        "assistant.chat",
        version=3,
    ),
    Guide(
        "assistant.settings",
        "Configure the Vimo chat provider",
        "Open Assistant Settings to see the current provider and model options. With "
        "settings write access, choose an available provider and model that supports tools, "
        "supply the required configuration securely and save. Vimo always "
        "applies the signed-in user's current permissions.",
        "assistant.settings",
        permissions=("assistant.settings.read",),
        version=3,
    ),
)
