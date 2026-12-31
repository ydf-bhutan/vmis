import uuid
from datetime import datetime

from sqlalchemy import and_, case, exists, select
from sqlalchemy.orm import aliased

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    CoordinatorApplication,
    OrganizationCoordinatorAssignment,
)
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User


def assignment_in_term(model, at):
    return and_(
        model.is_active.is_(True),
        model.started_at <= at,
        (model.ended_at.is_(None) | (model.ended_at > at)),
    )


def assignment_has_clearance(model, *, require_certificate: bool = True):
    """Check the source approval, and require its certificate for management."""
    application = CoordinatorApplication
    approval = (
        select(application.id)
        .where(
            application.id == model.source_application_id,
            application.applicant_user_id == model.user_id,
            application.status == "APPROVED",
        )
        .correlate(model)
    )
    if require_certificate:
        approval = approval.where(application.psea_status == "APPROVED")
    return model.source_application_id.is_(None) | exists(approval)


def effective_role_code(role_code, user_id, at, *, correlate=()):
    """Use applicant access while all current appointments await clearance."""
    pending_roles = []
    for code, model in (
        ("CLUSTER_COORDINATOR", OrganizationCoordinatorAssignment),
        ("DZONGKHAG_COORDINATOR", AdministrativeAreaCoordinatorAssignment),
    ):
        assignment = aliased(model)
        current = (
            select(assignment.id)
            .where(assignment.user_id == user_id, assignment_in_term(assignment, at))
            .correlate(*correlate)
        )
        pending_roles.append(
            and_(
                role_code == code,
                exists(current),
                ~exists(current.where(assignment_has_clearance(assignment))),
            )
        )
    account = aliased(User)
    approved = exists(
        select(account.id)
        .where(account.id == user_id, account.volunteer_enrolled_at.is_not(None))
        .correlate(*correlate)
    )
    baseline = case((approved, "VOLUNTEER"), else_="USER")
    return case(*((pending, baseline) for pending in pending_roles), else_=role_code)


def effective_account_roles(user_id: uuid.UUID, at: datetime, *columns):
    assigned_role = aliased(Role)
    return (
        select(*columns)
        .select_from(Role)
        .join(
            assigned_role,
            Role.code == effective_role_code(assigned_role.code, user_id, at),
        )
        .join(UserRole, UserRole.role_id == assigned_role.id)
        .where(
            UserRole.user_id == user_id,
            Role.is_active.is_(True),
            assigned_role.is_active.is_(True),
            (UserRole.expires_at.is_(None)) | (UserRole.expires_at > at),
        )
    )
