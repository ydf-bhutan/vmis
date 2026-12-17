import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"

export type CertificateKind = "EVENT" | "BADGE"

/** Facts shown on a certificate. Hidden details arrive as null. */
export type CertificateSummary = {
  certificate_code: string
  kind: CertificateKind
  recipient_name: string
  title: string
  event_title: string | null
  badge_name: string | null
  event_start: string | null
  event_end: string | null
  timezone_name: string
  verified_hours: number | string | null
  issuer: string
  signatories: { name: string; title: string }[]
  issued_at: string
}

export type MyCertificate = CertificateSummary & { verification_url: string }

export type OwnedCertificate = Pick<
  CertificateSummary,
  | "certificate_code"
  | "kind"
  | "title"
  | "event_title"
  | "badge_name"
  | "issued_at"
> & { id: string }

export type CertificateVerification = CertificateSummary & {
  status: "VALID" | "REVOKED" | "INVALID"
  signature_valid: boolean
  revoked_at: string | null
  pdf_sha256: string | null
  signature_algorithm: string
  key_fingerprint: string
  checked_at: string
}

export type IssuedCertificate = CertificateSummary & {
  id: string
  status: "ISSUED" | "REVOKED"
  revoked_at: string | null
  pdf_ready: boolean
}

export type IssuedCertificateFilters = {
  page?: number
  page_size?: number
  search?: string
  kind?: CertificateKind
  status?: "ISSUED" | "REVOKED"
}

export const issuedCertificateKeys = {
  all: (userId: string) => ["issued-certificates", userId] as const,
  list: (userId: string, scope: string, filters: IssuedCertificateFilters) =>
    ["issued-certificates", userId, scope, filters] as const,
}

function query(filters: IssuedCertificateFilters) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== "") params.set(key, String(value))
  }
  const text = params.toString()
  return text ? `?${text}` : ""
}

/** Public lookup by certificate ID (YVIA-…) or an older link's reference. */
export async function getCertificateVerification(
  reference: string,
  signal?: AbortSignal
) {
  const response = await apiRequest<ApiResponse<CertificateVerification>>(
    `/api/v1/events/certificates/verify/${encodeURIComponent(reference)}`,
    { signal, cache: "no-store" }
  )
  return response.data
}

/** The certificate drawn from its signed record, without signature images. */
export async function getCertificatePicture(
  reference: string,
  signal?: AbortSignal
) {
  const response = await apiRequest<ApiResponse<{ html: string }>>(
    `/api/v1/events/certificates/verify/${encodeURIComponent(reference)}/preview`,
    { signal, cache: "no-store" }
  )
  return response.data.html
}

export async function getIssuedCertificates(
  filters: IssuedCertificateFilters,
  signal?: AbortSignal
) {
  return authenticatedApiRequest<PaginatedApiResponse<IssuedCertificate>>(
    `/api/v1/events/certificates${query(filters)}`,
    { signal }
  )
}

export function getMyCertificates(
  page: number,
  pageSize: number,
  signal?: AbortSignal
) {
  return authenticatedApiRequest<PaginatedApiResponse<OwnedCertificate>>(
    `/api/v1/events/certificates/me${query({ page, page_size: pageSize })}`,
    { signal, cache: "no-store" }
  )
}

export function previewOwnedCertificate(
  certificateId: string,
  signal: AbortSignal
) {
  return authenticatedApiBlobRequest(
    `/api/v1/events/certificates/me/${encodeURIComponent(certificateId)}/pdf?inline=true`,
    { signal, cache: "no-store" }
  )
}

export async function getEventCertificates(
  eventId: string,
  filters: Omit<IssuedCertificateFilters, "kind">,
  signal?: AbortSignal
) {
  return authenticatedApiRequest<PaginatedApiResponse<IssuedCertificate>>(
    `/api/v1/events/${encodeURIComponent(eventId)}/certificates${query(filters)}`,
    { signal }
  )
}

export async function revokeCertificate(certificateId: string, reason: string) {
  await authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/events/certificates/${encodeURIComponent(certificateId)}/revoke`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason }),
    }
  )
}

export async function verifyCertificateCid(certificateId: string, cid: string) {
  const response = await authenticatedApiRequest<
    ApiResponse<{ matches: boolean }>
  >(
    `/api/v1/events/certificates/${encodeURIComponent(certificateId)}/verify-cid`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cid }),
    }
  )
  return response.data
}
