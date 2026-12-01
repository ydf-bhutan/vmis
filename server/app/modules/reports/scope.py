"""Shared role policy for report pages and report tools."""

from typing import Literal

from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.reports.repositories import ReportScope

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


def report_scope(actor: WorkflowActor, kind: str | None = None) -> ReportScope:
    role: Literal["ADMIN", "DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"]
    if "ADMIN" in actor.roles:
        role = "ADMIN"
    elif "DZONGKHAG_COORDINATOR" in actor.roles:
        role = "DZONGKHAG_COORDINATOR"
    elif "CLUSTER_COORDINATOR" in actor.roles:
        role = "CLUSTER_COORDINATOR"
    else:
        raise HTTPException(403, "An active reporting role is required")
    if kind is not None and kind not in ROLE_KINDS[role]:
        raise HTTPException(403, "Report access is outside your assigned role")
    return ReportScope(user_id=actor.user_id, role=role, actor=actor)
