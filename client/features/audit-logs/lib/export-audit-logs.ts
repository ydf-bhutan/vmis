import type { AuditLog } from "@/features/audit-logs/types/audit-log"

// Quote CSV fields and prevent spreadsheet formula execution.
export function auditLogsToCsv(logs: readonly AuditLog[]): string {
  function cell(value: string) {
    const safe = /^[\s]*[=+@-]/.test(value) ? `'${value}` : value
    return `"${safe.replaceAll('"', '""')}"`
  }
  const rows = logs.map((log) => [
    log.id,
    log.actor.name,
    log.actor.email,
    log.timestamp,
    log.action,
    log.module,
    log.target.id,
    log.target.name,
    log.status,
    log.description,
  ])
  return [
    [
      "Audit ID",
      "User",
      "Email",
      "Timestamp (ISO 8601)",
      "Action",
      "Module",
      "Affected record",
      "Target",
      "Status",
      "Details",
    ],
    ...rows,
  ]
    .map((row) => row.map(cell).join(","))
    .join("\r\n")
}

export function downloadAuditLogs(logs: readonly AuditLog[]) {
  const url = URL.createObjectURL(
    new Blob(["\uFEFF", auditLogsToCsv(logs)], {
      type: "text/csv;charset=utf-8;",
    })
  )
  const link = document.createElement("a")
  link.href = url
  link.download = "vmis-audit-logs.csv"
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
