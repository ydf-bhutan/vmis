import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { PaginatedApiResponse } from "@/lib/api/types"

export type EmailOptions = {
  email_enabled: boolean
  email_smtp_host: string
  email_smtp_port: number
  email_smtp_security: "STARTTLS" | "TLS"
  email_smtp_auth: "PASSWORD" | "IP_RELAY"
  email_smtp_username: string | null
  email_from_address: string | null
  email_from_name: string
  email_reply_to_address: string | null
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
  pause: { problem: string; retry_at: string } | null
}

type EmailStatus = "PENDING" | "PROCESSING" | "SENT" | "FAILED" | "CANCELLED"

export type EmailJob = {
  id: string
  recipient_name: string | null
  recipient_email: string
  /** What the email is about, in plain words. */
  description: string
  /** Why it has not been sent, in plain words. */
  problem: string | null
  status: EmailStatus
  updated_at: string
}

export type TestEmail = {
  id: string
  recipient_email: string
  status: EmailStatus
  problem: string | null
}

const path = "/api/v1/admin/email-settings"
const emailsPath = "/api/v1/admin/emails"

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

export function listFailedEmails(
  page: number,
  pageSize: number,
  signal?: AbortSignal
) {
  return authenticatedApiRequest<PaginatedApiResponse<EmailJob>>(
    `${emailsPath}?status=FAILED&page=${page}&page_size=${pageSize}`,
    { signal }
  )
}

export async function retryEmail(id: string) {
  return (
    await authenticatedApiRequest<{ data: EmailJob }>(
      `${emailsPath}/${id}/retry`,
      { method: "POST" }
    )
  ).data
}

export async function sendTestEmail() {
  return (
    await authenticatedApiRequest<{ data: TestEmail }>(`${path}/test`, {
      method: "POST",
    })
  ).data
}

export async function getTestEmail(id: string, signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<{ data: TestEmail }>(`${path}/test/${id}`, {
      signal,
    })
  ).data
}
