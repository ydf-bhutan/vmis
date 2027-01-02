"""Shared role policy for report pages and report tools."""

from typing import Literal

from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.reports.repositories.queries import ReportScope

ROLE_KINDS = {
    "ADMIN": {
        "volunteers",
        "events",
        "schools",
        "skills",
        "clusters",
        "dzongkhags",
        "submissions",
        "consolidated",
    },
    "DZONGKHAG_COORDINATOR": {
        "volunteers",
        "events",
        "schools",
        "skills",
        "clusters",
        "submissions",
        "consolidated",
    },
    "CLUSTER_COORDINATOR": {"volunteers", "events", "schools", "skills", "mine"},
}


# A custom role that already sees every volunteer and event may view the totals.
VIEW_ALL_AREAS = {"volunteers.read_all", "events.manage_all"}


def programme_view_role(actor: WorkflowActor) -> str:
    """Role whose programme activity this person may view. Viewing only.

    Preparing, submitting and reviewing reports still needs a built-in role.
    """
    if not actor.roles.intersection(ROLE_KINDS) and VIEW_ALL_AREAS <= actor.permissions:
        return "ADMIN"
    return report_scope(actor).role


def report_scope(actor: WorkflowActor, kind: str | None = None) -> ReportScope:
    role: Literal["ADMIN", "DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"]
    if "ADMIN" in actor.roles:
        role = "ADMIN"
    elif "DZONGKHAG_COORDINATOR" in actor.roles:
        role = "DZONGKHAG_COORDINATOR"
    elif "CLUSTER_COORDINATOR" in actor.roles:
        role = "CLUSTER_COORDINATOR"
    else:
        raise HTTPException(
            403,
            "Reports are available to administrators, coordinators with an active "
            "assignment, and people who can view all volunteers and events",
        )
    if kind is not None and kind not in ROLE_KINDS[role]:
        raise HTTPException(403, "Report access is outside your assigned role")
    return ReportScope(user_id=actor.user_id, role=role, actor=actor)
