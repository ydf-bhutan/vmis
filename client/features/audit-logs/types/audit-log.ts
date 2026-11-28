export type AuditLogStatus = "SUCCESS" | "FAILED"

export type AuditLog = {
  id: string
  timestamp: string
  action: string
  module: string
  status: AuditLogStatus
  actor: { name: string; email: string; role: string; school: string }
  target: { id: string; name: string; type: string; email?: string | null }
  description: string
  changes?: Record<string, unknown>
}
