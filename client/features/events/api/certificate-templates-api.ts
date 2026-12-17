import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

export type CertificateKind = "EVENT" | "BADGE"
export type CertificateDesign = "CLASSIC" | "MODERN" | "FRETWORK"

export type CertificateSignatory = {
  name: string
  title: string
  file_id: string | null
}

/** A saved template version. Legacy versions are read-only. */
export type CertificateTemplate = {
  id: string
  version: number
  kind: CertificateKind
  template_name: string
  design: CertificateDesign | null
  title: string
  statement: string
  show_event_date: boolean
  show_event_type: boolean
  show_hours: boolean
  signatories: CertificateSignatory[]
  is_legacy: boolean
  is_active: boolean
  is_in_use: boolean
  created_at: string
}

export type CertificateTemplateInput = {
  kind: CertificateKind
  template_name: string
  design: CertificateDesign
  title: string
  statement: string
  show_event_date: boolean
  show_event_type: boolean
  show_hours: boolean
  signatories: CertificateSignatory[]
}

export const certificateTemplateKeys = {
  all: (userId: string) => ["certificate-templates", userId] as const,
}

const jsonPost = (input: unknown) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(input),
})

export async function getCertificateTemplates(signal?: AbortSignal) {
  const response = await authenticatedApiRequest<
    ApiResponse<CertificateTemplate[]>
  >("/api/v1/events/certificate-templates", { signal })
  return response.data
}

export async function getCertificateTemplateAsset(
  templateId: string,
  fileId: string,
  signal?: AbortSignal
) {
  return authenticatedApiBlobRequest(
    `/api/v1/events/certificate-templates/${encodeURIComponent(templateId)}/assets/${encodeURIComponent(fileId)}`,
    { signal, headers: { Accept: "image/png, image/jpeg" } }
  )
}

/** Server-rendered HTML of a draft, shown in a sandboxed iframe. */
export async function previewCertificateTemplate(
  input: CertificateTemplateInput,
  signal?: AbortSignal
) {
  const response = await authenticatedApiRequest<ApiResponse<{ html: string }>>(
    "/api/v1/events/certificate-templates/preview",
    { ...jsonPost(input), signal }
  )
  return response.data.html
}

export async function previewCertificateTemplatePdf(
  input: CertificateTemplateInput
) {
  return authenticatedApiBlobRequest(
    "/api/v1/events/certificate-templates/preview/pdf",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/pdf",
      },
      body: JSON.stringify(input),
    }
  )
}

export async function createCertificateTemplate(
  input: CertificateTemplateInput
) {
  const response = await authenticatedApiRequest<
    ApiResponse<CertificateTemplate>
  >("/api/v1/events/certificate-templates", jsonPost(input))
  return response.data
}

export async function activateCertificateTemplate(id: string) {
  const response = await authenticatedApiRequest<
    ApiResponse<CertificateTemplate>
  >(`/api/v1/events/certificate-templates/${encodeURIComponent(id)}/activate`, {
    method: "POST",
  })
  return response.data
}

export async function deleteCertificateTemplate(id: string) {
  await authenticatedApiRequest<void>(
    `/api/v1/events/certificate-templates/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}
