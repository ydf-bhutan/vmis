"""Shared display identity for self-service and authentication responses."""

from app.modules.auth.schemas.current_user import CurrentUserRead
from app.modules.users.models import User, UserProfile
from app.modules.users.schemas.appearance import stored_appearance


def current_identity(
    user: User,
    profile: UserProfile | None,
    permissions: set[str],
    role_codes: set[str] | frozenset[str] = frozenset(),
    *,
    earns_service_hours: bool | None = None,
    has_own_organizations: bool | None = None,
) -> CurrentUserRead:
    names = {
        field: getattr(profile, field, None) for field in ("first_name", "last_name")
    }
    joined = " ".join(
        value.strip() for value in names.values() if value and value.strip()
    )
    return CurrentUserRead(
        id=user.id,
        email=user.email,
        username=user.username,
        status=user.status,
        permissions=sorted(permissions),
        role_codes=sorted(role_codes),
        earns_service_hours=earns_service_hours,
        has_own_organizations=has_own_organizations,
        **names,
        full_name=joined
        or ((profile.full_name or "").strip() if profile else None)
        or user.username,
        avatar_file_id=profile.profile_image_file_id if profile else None,
        appearance=stored_appearance(user.appearance),
    )
