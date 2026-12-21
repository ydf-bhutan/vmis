import { authenticatedApiRequest } from "@/lib/api/authenticated-request"

export type EmailOptions = {
  email_enabled: boolean
  email_smtp_host: string
  email_smtp_port: number
  email_smtp_security: "STARTTLS" | "TLS"
  email_smtp_auth: "PASSWORD" | "IP_RELAY"
  email_smtp_username: string | null
  email_from_address: string | null
  email_from_name: string
  email_rate_per_minute: number
  email_daily_limit: number
  email_critical_rate_reserve: number
  email_critical_daily_reserve: number
  notification_max_inflight: number
  email_critical_inflight_reserve: number
  email_smtp_timeout_seconds: number
  email_job_lease_seconds: number
  email_max_attempts: number
  email_retry_base_seconds: number
  email_retry_max_seconds: number
  email_verification_ttl_seconds: number
}

export type EmailSettings = EmailOptions & {
  version: number
  source: "environment" | "saved"
  updated_at: string | null
  password_source: "environment" | "saved" | "none" | "unavailable"
  can_store_password: boolean
  allowed_smtp_hosts: string[]
}

export type EmailQuota = {
  enabled: boolean
  windows: {
    window: "minute" | "day"
    limit: number
    reserved: number
    used: number
    critical_used: number
  }[]
  counts: Record<string, number>
  oldest_ready_critical_at: string | null
  last_accepted_at: string | null
  pause: { reason: string; retry_at: string } | null
}

const path = "/api/v1/admin/email-settings"

export async function getEmailSettings(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<{ data: EmailSettings }>(path, { signal })
  ).data
}

export async function getEmailQuota(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<{ data: EmailQuota }>(`${path}/quota`, {
      signal,
    })
  ).data
}

export async function saveEmailSettings(
  values: EmailOptions & {
    version: number
    smtp_password: string | null
    use_environment_password: boolean
  }
) {
  return (
    await authenticatedApiRequest<{ data: EmailSettings }>(path, {
      method: "PUT",
      body: JSON.stringify(values),
    })
  ).data
}

export async function resetEmailSettings(version: number) {
  return (
    await authenticatedApiRequest<{ data: EmailSettings }>(`${path}/reset`, {
      method: "POST",
      body: JSON.stringify({ version }),
    })
  ).data
}
