import type { ReportingRole } from "@/features/dashboard/lib/navigation"
import type { ReportPageKind } from "../types"

// Mirrors ROLE_KINDS in server/app/modules/reports/services/scope.py. The server decides.
const reportPages: Record<
  ReportingRole,
  readonly (ReportPageKind | "overview")[]
> = {
  ADMIN: [
    "overview",
    "volunteers",
    "events",
    "schools",
    "skills",
    "clusters",
    "dzongkhags",
    "submissions",
    "consolidated",
    "system",
  ],
  DZONGKHAG_COORDINATOR: [
    "overview",
    "volunteers",
    "events",
    "schools",
    "skills",
    "clusters",
    "submissions",
    "consolidated",
  ],
  CLUSTER_COORDINATOR: [
    "overview",
    "volunteers",
    "events",
    "schools",
    "skills",
    "my-reports",
  ],
}

export function canOpenReportPage(
  role: ReportingRole | null,
  kind: ReportPageKind | "overview"
) {
  return role !== null && reportPages[role].includes(kind)
}
