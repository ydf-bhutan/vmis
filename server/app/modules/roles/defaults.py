"""Default grants for newly provisioned system roles."""

from app.modules.permissions.catalog import PERMISSION_GROUPS

SYSTEM_ROLES = {
    "ADMIN": ("Administrator", "Administers the VMIS platform."),
    "CLUSTER_COORDINATOR": (
        "Cluster Coordinator",
        "Coordinates assigned Organizations / Institutions.",
    ),
    "DZONGKHAG_COORDINATOR": (
        "Dzongkhag Coordinator",
        "Coordinates assigned Dzongkhags.",
    ),
    "USER": ("User", "Basic account access and self-service."),
    "VOLUNTEER": ("Volunteer", "Participates in VMIS as an approved volunteer."),
}

USER_PERMISSIONS = {
    "assistant.guidance.use",
    "assistant.personal.use",
    "assistant.actions.use",
    "account.self_service",
    "files.own",
    "events.browse",
    "feedback.participate",
}
VOLUNTEER_PERMISSIONS = USER_PERMISSIONS | {"events.participate", "testimonials.submit"}
COORDINATOR_PERMISSIONS = VOLUNTEER_PERMISSIONS | {
    "assistant.coordination.use",
    "assistant.reporting.use",
    "organizations.scoped",
    "organizations.members_scoped",
    "volunteers.view_scoped",
    "consent.review_scoped",
    "portfolio.review_scoped",
    "events.organize",
    "events.release",
    "events.attendance",
    "reports.view",
    "catalogs.view",
}
DEFAULT_GRANTS = {
    "ADMIN": set(PERMISSION_GROUPS)
    - {"reports.cluster", "reports.district", "reports.district_inbox"},
    "CLUSTER_COORDINATOR": COORDINATOR_PERMISSIONS | {"reports.cluster"},
    "DZONGKHAG_COORDINATOR": COORDINATOR_PERMISSIONS
    | {
        "events.coordinators",
        "reports.district",
        "reports.district_inbox",
        "coordinators.assignments_view_scoped",
        "organizations.proposals_scoped",
        "accounts.view",
        "accounts.manage",
        "accounts.status",
        "access.view",
        "access.assign",
    },
    "USER": USER_PERMISSIONS,
    "VOLUNTEER": VOLUNTEER_PERMISSIONS,
}

LEGACY_ROLE_CODES = frozenset({"APPLICANT", "COORDINATOR"})
