export type AuditLogStatus = "SUCCESS" | "FAILED" | (string & {})

export type AuditLog = {
  id: string
  timestamp: string
  action: string
  module: string
  status: AuditLogStatus
  actor: { name: string; email: string; role: string; school: string }
  target: { id: string; name: string; type: string }
  beforeData?: Record<string, unknown> | null
  afterData?: Record<string, unknown> | null
  description: string
}

export type ApiAuditLog = {
  id: string
  actor_user_id: string | null
  actor_name: string | null
  action: string
  module: string
  target_type: string | null
  target_id: string | null
  status: string
  before_data: Record<string, unknown> | null
  after_data: Record<string, unknown> | null
  metadata: Record<string, unknown> | null
  occurred_at: string
}
