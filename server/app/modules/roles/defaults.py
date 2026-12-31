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

USER_PERMISSIONS = {"personal.use", "portfolio.add_own", "vimo.use"}
VOLUNTEER_PERMISSIONS = USER_PERMISSIONS | {"events.take_part"}
COORDINATOR_PERMISSIONS = VOLUNTEER_PERMISSIONS | {
    "vimo.staff",
    "organizations.manage_assigned",
    "volunteers.view_scoped",
    "consent.review_scoped",
    "portfolio.review_scoped",
    "events.view",
    "events.run",
    "reports.view",
    "reports.prepare",
    "catalogs.view",
}
DEFAULT_GRANTS = {
    # Coordinator reports follow a live assignment, which administrators do not have.
    # Skills and achievements build a volunteer's record; administrators review them.
    "ADMIN": set(PERMISSION_GROUPS) - {"reports.prepare", "portfolio.add_own"},
    "CLUSTER_COORDINATOR": COORDINATOR_PERMISSIONS,
    "DZONGKHAG_COORDINATOR": COORDINATOR_PERMISSIONS
    | {
        "events.choose_coordinators",
        "coordinators.assignments_view_scoped",
        "organizations.requests_assigned",
        "accounts.view",
        "accounts.administer",
    },
    "USER": USER_PERMISSIONS,
    "VOLUNTEER": VOLUNTEER_PERMISSIONS,
}

# The Administrator role never loses these: its own account, people, roles and
# settings, which put everything else back, and the record of who changed what.
ADMIN_REQUIRED_PERMISSIONS = frozenset(
    {
        "personal.use",
        "accounts.administer",
        "access.administer",
        "system.configure",
        "audit.review",
    }
)

LEGACY_ROLE_CODES = frozenset({"APPLICANT", "COORDINATOR"})
