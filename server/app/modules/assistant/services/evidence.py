"""Record the VMIS data that an answer may depend on."""

from dataclasses import dataclass, field
from uuid import UUID

from app.modules.reports.assistant_schemas import ReportContext

REPORT_EVIDENCE_KEYS = frozenset({"report_scope", "report_context", "report_events"})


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

    def snapshot(self) -> dict | None:
        snapshot = {}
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
        return snapshot or None
