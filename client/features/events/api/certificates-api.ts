import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"

export type CertificateVerification = {
  certificate_id: string
  certificate_number: string
  volunteer_name: string
  event_title: string | null
  badge_name?: string | null
  volunteer_hours: number | string
  issued_at: string
  status: "VALID" | "REVOKED" | "INVALID"
  signature_valid: boolean
  signature_algorithm: string
  key_id: string
}

export async function getCertificateVerification(
  certificateId: string,
  signal?: AbortSignal
) {
  const response = await apiRequest<ApiResponse<CertificateVerification>>(
    `/api/v1/events/certificates/${encodeURIComponent(certificateId)}/verify`,
    { signal }
  )
  return response.data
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
