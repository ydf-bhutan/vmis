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
}

USER_PERMISSIONS = {
    "assistant.guidance.use",
    "account.self_service",
    "files.own",
    "events.browse",
    "events.participate",
    "testimonials.submit",
    "feedback.participate",
}
COORDINATOR_PERMISSIONS = USER_PERMISSIONS | {
    "assistant.shortlisting.use",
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
}

LEGACY_ROLE_CODES = frozenset({"APPLICANT", "VOLUNTEER", "COORDINATOR"})
