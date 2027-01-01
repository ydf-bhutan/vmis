import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"

export const certificateRequestLabels = {
  PENDING: "Awaiting review",
  REJECTED: "Rejected",
  ISSUING: "Approved · issuing",
  ISSUED: "Issued",
  FAILED: "Issuance needs attention",
} as const

export type CertificateRequestStatus = keyof typeof certificateRequestLabels

export type CertificateRequest = {
  id: string
  event_id: string
  event_title: string
  event_type: string
  event_start_at: string | null
  event_end_at: string | null
  timezone_name: string
  requester_name: string
  requested_at: string
  rationale: string
  issued_directly?: boolean
  requested_recipient_count: number
  status: CertificateRequestStatus
  decided_at: string | null
  reviewer_name: string | null
  rejection_reason: string | null
  approved_recipient_count: number | null
  issued_recipient_count: number | null
  issued_at: string | null
}

export type CertificateReview = CertificateRequest & {
  eligible_recipient_count: number | null
  recipient_version: string | null
  legacy_certificate_count: number
}

type EventCertificateRequests = {
  can_request: boolean
  direct_issue_recipient_version?: string | null
  eligible_recipient_count: number
  legacy_certificate_count: number
  history: CertificateRequest[]
}

const events = "/api/v1/events"
const queue = `${events}/certificate-requests`
const eventRequests = (id: string) =>
  `${events}/${encodeURIComponent(id)}/certificate-requests`

export const certificateRequestKeys = {
  all: ["event-certificate-requests"] as const,
  actor: (id: string) => [...certificateRequestKeys.all, id] as const,
}

export async function getEventCertificateRequests(
  id: string,
  signal: AbortSignal
) {
  const response = await authenticatedApiRequest<
    ApiResponse<EventCertificateRequests>
  >(eventRequests(id), { signal })
  return response.data
}

export async function submitEventCertificateRequest(
  id: string,
  rationale: string
) {
  const response = await authenticatedApiRequest<
    ApiResponse<CertificateRequest>
  >(eventRequests(id), { method: "POST", body: JSON.stringify({ rationale }) })
  return response.data
}

export async function issueEventCertificates(
  id: string,
  rationale: string,
  recipientVersion: string
) {
  const response = await authenticatedApiRequest<
    ApiResponse<CertificateRequest>
  >(`${eventRequests(id)}/issue`, {
    method: "POST",
    body: JSON.stringify({ rationale, recipient_version: recipientVersion }),
  })
  return response.data
}

export function listCertificateRequests(
  status: CertificateRequestStatus | "all",
  page: number,
  signal: AbortSignal
) {
  const params = new URLSearchParams({ page: String(page), page_size: "20" })
  if (status !== "all") params.set("status", status)
  return authenticatedApiRequest<PaginatedApiResponse<CertificateRequest>>(
    `${queue}?${params}`,
    { signal }
  )
}

export async function getCertificateRequestReview(
  id: string,
  signal: AbortSignal
) {
  const response = await authenticatedApiRequest<
    ApiResponse<CertificateReview>
  >(`${queue}/${encodeURIComponent(id)}`, { signal })
  return response.data
}

export type CertificateReviewAction =
  | { type: "approve"; recipient_version: string }
  | { type: "reject"; reason: string }
  | { type: "retry" }

export async function decideCertificateRequest(
  id: string,
  action: CertificateReviewAction
) {
  const { type, ...body } = action
  const response = await authenticatedApiRequest<
    ApiResponse<CertificateRequest>
  >(`${queue}/${encodeURIComponent(id)}/${type}`, {
    method: "POST",
    body: JSON.stringify(body),
  })
  return response.data
}
