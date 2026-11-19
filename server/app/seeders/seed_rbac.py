"""Idempotently seed RBAC permissions, built-in roles, and an initial admin."""

import asyncio
import re
from uuid import uuid4

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.modules.auth.models import AuthSession
from app.modules.auth.services.security import hash_password
from app.modules.permissions.catalog import DEFINITIONS, RETIRED_CODES
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.seeders.announcement_permissions import ANNOUNCEMENT_PERMISSIONS
from app.seeders.badge_permissions import BADGE_PERMISSIONS
from app.seeders.email_permissions import EMAIL_PERMISSIONS
from app.seeders.event_permissions import EVENT_PERMISSIONS
from app.seeders.event_skill_permissions import EVENT_SKILL_PERMISSIONS
from app.seeders.feedback_permissions import FEEDBACK_PERMISSIONS
from app.seeders.file_permissions import FILE_PERMISSIONS, OWN_FILE_PERMISSIONS
from app.seeders.location_permissions import LOCATION_PERMISSIONS
from app.seeders.notification_permissions import NOTIFICATION_PERMISSIONS
from app.seeders.occupation_permissions import OCCUPATION_PERMISSIONS
from app.seeders.onboarding_permissions import (
    ONBOARDING_PERMISSIONS,
    SCOPED_CONSENT_PERMISSIONS,
)
from app.seeders.opportunity_catalog_permissions import OPPORTUNITY_CATALOG_PERMISSIONS
from app.seeders.portfolio_record_permissions import PORTFOLIO_RECORD_PERMISSIONS
from app.seeders.resource_permissions import RESOURCE_PERMISSIONS
from app.seeders.testimonial_permissions import TESTIMONIAL_PERMISSIONS

PERMISSIONS = {
    "audit_logs.read": (
        "View audit logs",
        "Read retained audit history and deletion reasons.",
    ),
    "qualifications.read": ("Read qualifications", "View qualification catalog."),
    "qualifications.create": ("Create qualifications", "Create qualification choices."),
    "qualifications.update": ("Update qualifications", "Edit qualification choices."),
    "qualifications.delete": (
        "Delete qualifications",
        "Permanently delete unused qualification choices.",
    ),
    "qualifications.deactivate": (
        "Activate or deactivate qualifications",
        "Change qualification availability.",
    ),
    "users.read": ("View users", "View user accounts."),
    "users.create": ("Create users", "Create user accounts."),
    "users.update": (
        "Update users",
        "Update user accounts.",
    ),
    "users.activate": ("Activate users", "Activate user accounts."),
    "users.delete": ("Delete users", "Delete user accounts while preserving history."),
    "users.deactivate": (
        "Deactivate users",
        "Deactivate user accounts.",
    ),
    "users.resend_invitation": (
        "Resend invitations",
        "Issue replacement invitations to pending users.",
    ),
    "users.send_recovery_link": (
        "Send recovery links",
        "Issue password recovery links to active users.",
    ),
    "roles.read": ("Read roles", "View roles and their assigned permissions."),
    "roles.create": ("Create roles", "Create roles."),
    "roles.update": ("Update roles", "Update role definitions."),
    "roles.delete": ("Delete roles", "Delete custom roles."),
    "roles.assign": ("Assign roles", "Assign roles to users."),
    "permissions.read": ("Read permissions", "View available permissions."),
    "permissions.update": (
        "Assign role permissions",
        "Assign or remove system permissions on roles.",
    ),
    "activities.read": ("Read activities", "View volunteer activities."),
    "activities.create": ("Create activities", "Create volunteer activities."),
    "activities.update": ("Update activities", "Update volunteer activities."),
    "activities.delete": ("Delete activities", "Delete volunteer activities."),
    "registrations.read": ("Read registrations", "View activity registrations."),
    "registrations.create": ("Register for activities", "Register for activities."),
    "registrations.cancel": ("Cancel registrations", "Cancel own registrations."),
    "checkins.read": ("Read check-ins", "View volunteer check-ins."),
    "checkins.record": ("Record check-ins", "Record volunteer attendance."),
    "hours.read": ("Read service hours", "View verified service hours."),
    "hours.verify": ("Verify service hours", "Verify submitted service hours."),
    "reports.read": ("Read reports", "View operational reports."),
    "settings.read": ("Read settings", "View system settings."),
    "settings.update": ("Update settings", "Update system settings."),
    "profile.read": ("Read own profile", "View own volunteer profile."),
    "profile.update": ("Update own profile", "Update own volunteer profile."),
    "volunteer_terms.read": ("Read volunteer terms", "View volunteer terms."),
    "volunteer_terms.create": ("Create volunteer terms", "Create volunteer terms."),
    "volunteer_terms.update": ("Update volunteer terms", "Edit volunteer terms."),
    "volunteer_terms.delete": (
        "Delete volunteer terms",
        "Delete unused volunteer terms.",
    ),
    "volunteer_terms.deactivate": (
        "Activate or deactivate volunteer terms",
        "Change volunteer-term availability.",
    ),
    "resource_categories.read": (
        "Read resource categories",
        "View resource categories.",
    ),
    "resource_categories.create": (
        "Create resource categories",
        "Create resource categories.",
    ),
    "resource_categories.update": (
        "Update resource categories",
        "Edit resource categories.",
    ),
    "resource_categories.delete": (
        "Delete resource categories",
        "Delete unused resource categories.",
    ),
    "resource_categories.deactivate": (
        "Activate or deactivate resource categories",
        "Change resource-category availability.",
    ),
    "sdgs.read": ("Read SDGs", "View Sustainable Development Goals."),
    "sdgs.create": ("Create SDGs", "Create Sustainable Development Goals."),
    "sdgs.update": ("Update SDGs", "Edit Sustainable Development Goals."),
    "sdgs.delete": ("Delete SDGs", "Delete unused Sustainable Development Goals."),
    "sdgs.deactivate": (
        "Activate or deactivate SDGs",
        "Change Sustainable Development Goal availability.",
    ),
}

ADMIN_ROLE = "ADMIN"
PERMISSIONS.update(EVENT_SKILL_PERMISSIONS)
PERMISSIONS.update(EVENT_PERMISSIONS)
PERMISSIONS.update(BADGE_PERMISSIONS)
PERMISSIONS.update(NOTIFICATION_PERMISSIONS)
PERMISSIONS.update(OCCUPATION_PERMISSIONS)
PERMISSIONS.update(OPPORTUNITY_CATALOG_PERMISSIONS)
PERMISSIONS.update(LOCATION_PERMISSIONS)
PERMISSIONS.update(ANNOUNCEMENT_PERMISSIONS)
PERMISSIONS.update(RESOURCE_PERMISSIONS)
PERMISSIONS.update(TESTIMONIAL_PERMISSIONS)
PERMISSIONS.update(PORTFOLIO_RECORD_PERMISSIONS)
PERMISSIONS.update(FILE_PERMISSIONS)
PERMISSIONS.update(FEEDBACK_PERMISSIONS)
PERMISSIONS.update(ONBOARDING_PERMISSIONS)
PERMISSIONS.update(EMAIL_PERMISSIONS)
PERMISSIONS.update(
    {code: (item["name"], item["description"]) for code, item in DEFINITIONS.items()}
)
COORDINATOR_ROLE = "COORDINATOR"
VOLUNTEER_ROLE = "VOLUNTEER"

ALL_PERMISSIONS = set(PERMISSIONS)
EVENT_EDITOR_CATALOG_PERMISSIONS = {
    "event_types.read",
    "skills.read",
    "focus_areas.read",
    "sdgs.read",
    "gnh_pillars.read",
}
ROLE_PERMISSIONS = {
    ADMIN_ROLE: ALL_PERMISSIONS,
    COORDINATOR_ROLE: OWN_FILE_PERMISSIONS
    | {
        "users.read",
        "activities.read",
        "activities.create",
        "activities.update",
        "registrations.read",
        "checkins.read",
        "checkins.record",
        "hours.read",
        "hours.verify",
        "reports.read",
        "feedback.delete_own",
    },
    VOLUNTEER_ROLE: OWN_FILE_PERMISSIONS
    | {
        "activities.read",
        "registrations.create",
        "registrations.cancel",
        "profile.read",
        "profile.update",
        "hours.read",
        "testimonials.read_own",
        "testimonials.create_own",
        "testimonials.withdraw_own",
        "testimonials.delete_own",
        "feedback.submit",
        "feedback.delete_own",
    },
}
ROLE_PERMISSIONS.update(
    {
        "APPLICANT": OWN_FILE_PERMISSIONS
        | {"profile.read", "profile.update", "feedback.delete_own"},
        "CLUSTER_COORDINATOR": OWN_FILE_PERMISSIONS
        | SCOPED_CONSENT_PERMISSIONS
        | EVENT_EDITOR_CATALOG_PERMISSIONS
        | {
            "profile.read",
            "profile.update",
            "testimonials.read_own",
            "testimonials.create_own",
            "hours.read",
            "hours.verify",
            "testimonials.withdraw_own",
            "testimonials.delete_own",
            "feedback.submit",
            "feedback.delete_own",
            "volunteers.read_scoped",
            "organizations.read_scoped",
            "organizations.update_scoped",
            "organizations.memberships.read_scoped",
            "organizations.memberships.review",
            "events.read",
            "events.create",
            "events.update",
            "events.publish",
            "reports.read",
        },
        "DZONGKHAG_COORDINATOR": OWN_FILE_PERMISSIONS
        | SCOPED_CONSENT_PERMISSIONS
        | EVENT_EDITOR_CATALOG_PERMISSIONS
        | {
            "profile.read",
            "profile.update",
            "testimonials.read_own",
            "testimonials.create_own",
            "hours.read",
            "hours.verify",
            "testimonials.withdraw_own",
            "testimonials.delete_own",
            "volunteers.read_scoped",
            "organizations.read_scoped",
            "organizations.update_scoped",
            "organizations.memberships.read_scoped",
            "organizations.memberships.review",
            "organizations.requests.read_scoped",
            "organizations.requests.approve",
            "organizations.requests.reject",
            "organizations.requests.request_revision",
            "users.read",
            "users.create",
            "users.update",
            "users.deactivate",
            "roles.read",
            "roles.assign",
            "permissions.read",
            "activities.read",
            "activities.create",
            "activities.update",
            "activities.delete",
            "registrations.read",
            "checkins.read",
            "checkins.record",
            "reports.read",
            "feedback.submit",
            "feedback.delete_own",
            "events.read",
            "events.create",
            "events.update",
            "events.publish",
        },
    }
)
for _role in ("CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"):
    ROLE_PERMISSIONS[_role].update(
        {"portfolio_records.read_scoped", "portfolio_records.review_scoped"}
    )

ROLE_DETAILS = {
    ADMIN_ROLE: ("Administrator", "Full system administration access."),
    COORDINATOR_ROLE: (
        "Coordinator (legacy)",
        "Manage cluster activities and verify volunteer attendance and service hours.",
    ),
    "DZONGKHAG_COORDINATOR": (
        "Dzongkhag Coordinator",
        "Manage users and activities across a dzongkhag and assign existing roles.",
    ),
    VOLUNTEER_ROLE: ("Volunteer", "Self-registered volunteer access."),
}
ROLE_DETAILS.update(
    {
        "APPLICANT": (
            "Applicant",
            "Basic authenticated applicant capabilities without coordinator privileges.",
        ),
        "CLUSTER_COORDINATOR": (
            "Cluster Coordinator",
            "Approved organization-scoped coordinator; live assignment required.",
        ),
        "DZONGKHAG_COORDINATOR": (
            "Dzongkhag Coordinator",
            "Approved administrative-area coordinator; live assignment required.",
        ),
    }
)

PERMISSION_CATEGORIES = {
    "qualifications": "Categories & Frameworks",
    "announcements": "Organization & Administration",
    "testimonials": "Organization & Administration",
    "notifications": "Organization & Administration",
    "badge_rules": "Categories & Frameworks",
    "event_types": "Categories & Frameworks",
    "skills": "Categories & Frameworks",
    "occupations": "Categories & Frameworks",
    "audit_logs": "Audit Logs",
    "users": "User Management",
    "profile": "User Management",
    "roles": "User Management",
    "permissions": "User Management",
    "settings": "Organization & Administration",
    "reports": "Organization & Administration",
    "feedback": "Communication",
    "volunteer_terms": "Categories & Frameworks",
    "resource_categories": "Categories & Frameworks",
    "sdgs": "Categories & Frameworks",
    "activities": "Event Management",
    "registrations": "Event Management",
    "checkins": "Event Management",
    "hours": "Event Management",
}
ROLE_PERMISSIONS = {
    role: set(codes) - RETIRED_CODES for role, codes in ROLE_PERMISSIONS.items()
}


def required_admin_settings() -> tuple[str, str, str, str, str]:
    settings = get_settings()
    values = (
        settings.admin_email,
        settings.admin_username,
        settings.admin_password,
        settings.admin_first_name,
        settings.admin_last_name,
    )
    if any(value is None or not value.strip() for value in values):
        raise SystemExit(
            "Set ADMIN_EMAIL, ADMIN_USERNAME, ADMIN_PASSWORD, "
            "ADMIN_FIRST_NAME, and ADMIN_LAST_NAME before seeding."
        )
    email, username, password, first_name, last_name = values
    assert email and username and password and first_name and last_name
    if len(password) < 12 or len(password) > 128:
        raise SystemExit("ADMIN_PASSWORD must contain 12 to 128 characters.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,100}", username.strip()):
        raise SystemExit("ADMIN_USERNAME must use 3 to 100 letters, digits, _, . or -.")
    if len(email.strip()) > 255:
        raise SystemExit("ADMIN_EMAIL must be at most 255 characters.")
    if (
        not first_name.strip()
        or not last_name.strip()
        or len(first_name.strip()) > 100
        or len(last_name.strip()) > 100
    ):
        raise SystemExit("Admin names must contain 1 to 100 nonblank characters.")
    return (
        email.strip().lower(),
        username.strip().lower(),
        password,
        first_name.strip(),
        last_name.strip(),
    )


async def seed(session: AsyncSession) -> None:
    email, username, password, first_name, last_name = required_admin_settings()

    permissions: dict[str, Permission] = {}
    for code, (name, description) in PERMISSIONS.items():
        definition = DEFINITIONS.get(code)
        category = (
            "Categories & Frameworks"
            if code == "organizations.types.delete"
            else PERMISSION_CATEGORIES.get(code.partition(".")[0], "Other")
        )
        if definition:
            category = definition["category"]
        module = definition["module"] if definition else code.split(".", 1)[0]
        permission = await session.scalar(
            select(Permission).where(Permission.code == code)
        )
        if permission is None:
            permission = Permission(
                code=code,
                name=name,
                description=description,
                module=module,
                category=category,
                is_active=code not in RETIRED_CODES,
            )
            session.add(permission)
        else:
            permission.name = name
            permission.description = description
            permission.module = module
            permission.category = category
            if code in RETIRED_CODES:
                permission.is_active = False
        permissions[code] = permission

    roles: dict[str, Role] = {}
    for code, (name, description) in ROLE_DETAILS.items():
        role = await session.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(
                code=code,
                name=name,
                description=description,
                is_system_role=True,
                is_active=True,
            )
            session.add(role)
        else:
            role.name = name
            role.description = description
            role.is_system_role = True
            role.is_active = True
        roles[code] = role

    await session.flush()
    for role_code, permission_codes in ROLE_PERMISSIONS.items():
        role = roles[role_code]
        for permission_code in permission_codes:
            existing = await session.get(
                RolePermission, (role.id, permissions[permission_code].id)
            )
            if existing is None:
                session.add(
                    RolePermission(
                        role_id=role.id,
                        permission_id=permissions[permission_code].id,
                    )
                )

    matches = list(
        (
            await session.scalars(
                select(User).where(
                    User.deleted_at.is_(None),
                    or_(
                        func.lower(User.email) == email,
                        func.lower(User.username) == username,
                    ),
                )
            )
        ).all()
    )
    if len(matches) > 1 or any(
        user.email.lower() != email or user.username.lower() != username
        for user in matches
    ):
        raise SystemExit(
            "An existing account conflicts with ADMIN_EMAIL or ADMIN_USERNAME; "
            "resolve the identity before seeding."
        )

    if matches:
        admin = matches[0]
    else:
        admin = User(
            id=uuid4(),
            email=email,
            username=username,
            password_hash=await run_in_threadpool(hash_password, password),
            status=UserStatus.ACTIVE,
        )
        admin.profile = UserProfile(first_name=first_name, last_name=last_name)
        session.add(admin)
        await session.flush()

    has_admin_role = await session.get(UserRole, (admin.id, roles[ADMIN_ROLE].id))
    # This configured operator-controlled account is provisioned by the seeder;
    # public registrations must prove ownership through email verification.
    if admin.email_verified_at is None:
        from datetime import UTC, datetime

        timestamp = datetime.now(UTC)
        admin.email_verified_at = timestamp
        admin.auth_version = (admin.auth_version or 0) + 1
        await session.execute(
            update(AuthSession)
            .where(AuthSession.user_id == admin.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=timestamp)
        )
    if has_admin_role is None:
        session.add(UserRole(user_id=admin.id, role_id=roles[ADMIN_ROLE].id))
    await session.commit()


async def main() -> None:
    async with get_session_factory()() as session:
        await seed(session)
    print("RBAC permissions and roles seeded; admin role assigned.")


if __name__ == "__main__":
    asyncio.run(main())
