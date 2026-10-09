export const AUDIT_LIST = "/dashboard/audit-logs"
export function formatAuditTime(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? "Not recorded"
    : date.toLocaleString(undefined, {
        month: "short",
        day: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
}
export function auditListHref(search: string, status: string, page: number) {
  const params = new URLSearchParams()
  if (search) params.set("q", search)
  if (status !== "ALL") params.set("status", status)
  if (page > 1) params.set("page", String(page))
  return AUDIT_LIST + (params.size ? `?${params}` : "")
}
export function safeAuditReturn(value: string | null) {
  try {
    const url = new URL(value ?? AUDIT_LIST, "https://vmis.invalid")
    if (url.origin === "https://vmis.invalid" && url.pathname === AUDIT_LIST)
      return url.pathname + url.search
  } catch {}
  return AUDIT_LIST
}
export function formatRecordedValue(value: unknown) {
  if (value === undefined) return "Not recorded"
  if (value === null) return "null"
  return typeof value === "string" ? value : JSON.stringify(value)
}
