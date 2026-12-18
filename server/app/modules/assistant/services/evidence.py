"""Record the VMIS data that an answer may depend on."""

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from app.modules.reports.assistant_schemas import ReportContext

REPORT_EVIDENCE_KEYS = frozenset({"report_scope", "report_context", "report_events"})
MANAGED_EVENT_LIMIT = 25


@dataclass
class Evidence:
    guides: dict[str, int] = field(default_factory=dict)
    reporting_enabled: bool = False
    reporting_attempted: bool = False
    report_scope: str | None = None
    report_context: ReportContext | None = None
    report_sources: dict[str, str] = field(default_factory=dict)
    required_report_sources: set[str] = field(default_factory=set)
    report_events: set[UUID] = field(default_factory=set)
    # Coordination answers stay readable only while these events remain visible.
    managed_events: set[UUID] = field(default_factory=set)

    def snapshot(self) -> dict | None:
        snapshot: dict[str, Any] = {}
        if self.guides:
            snapshot["guides"] = self.guides
        if self.report_scope:
            snapshot["report_scope"] = self.report_scope
            if self.report_events:
                snapshot["report_events"] = sorted(
                    str(event_id) for event_id in self.report_events
                )
            if self.report_context:
                snapshot["report_context"] = self.report_context.model_dump(mode="json")
        if self.managed_events:
            snapshot["managed_events"] = sorted(
                str(event_id) for event_id in self.managed_events
            )
        return snapshot or None
