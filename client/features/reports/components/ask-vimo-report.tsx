import type { ReportContext } from "@/features/assistant/api/chat-stream"
import type { ReportFilters } from "../types"

export function activityContext(
  filters: ReportFilters,
  dataset: ReportContext["dataset"] = "activity"
): ReportContext {
  return {
    dataset,
    date_from: filters.date_from,
    date_to: filters.date_to,
    organization_id: filters.organization_id || undefined,
    dzongkhag_id: filters.dzongkhag_id || undefined,
    event_type_id: filters.event_type_id || undefined,
    event_status: filters.event_status || undefined,
  }
}
