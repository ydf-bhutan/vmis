import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

export type CertificateTemplate = {
  id: string
  version: number
  template_name: string
  brand_label: string
  certificate_title: string
  intro_text: string
  participation_text: string
  accent_color: string
  orientation: "LANDSCAPE" | "PORTRAIT"
  organization_name: string | null
  organization_logo_data: string | null
  background_svg: string | null
  html_template: string | null
  document_template_data: string | null
  document_template_format: "DOCX" | null
  text_color: string
  font_family: "SERIF" | "SANS" | "CLASSIC"
  signature_blocks: { image_data: string; name: string; title: string }[]
  layout_json: CertificateVisualLayout | null
  show_event_type: boolean
  show_event_date: boolean
  show_certificate_number: boolean
  is_active: boolean
  is_in_use: boolean
  created_at: string
}

export type CertificateLayoutElement = {
  id: string
  type: "dynamic_text" | "static_text" | "image"
  field: string | null
  text: string | null
  file_id: string | null
  x: number
  y: number
  width: number
  height: number
  font_family: "SERIF" | "SANS" | "CLASSIC"
  font_size: number
  font_weight: "normal" | "bold"
  color: string
  alignment: "left" | "center" | "right"
  rotation: number
  z_index: number
}

export type CertificateVisualLayout = {
  orientation: "LANDSCAPE" | "PORTRAIT"
  canvas_width: 842
  canvas_height: 595 | 1191
  elements: CertificateLayoutElement[]
}

export type CertificateTemplateInput = Omit<
  CertificateTemplate,
  | "id"
  | "version"
  | "is_active"
  | "is_in_use"
  | "created_at"
  | "html_template"
  | "document_template_data"
  | "document_template_format"
>

export const certificateTemplateKeys = {
  all: (userId: string) => ["certificate-templates", userId] as const,
}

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

export async function getDocxCertificateTemplatePreview(
  templateId: string,
  signal?: AbortSignal
) {
  return authenticatedApiBlobRequest(
    `/api/v1/events/certificate-templates/${encodeURIComponent(templateId)}/preview/pdf`,
    { signal, headers: { Accept: "application/pdf" } }
  )
}

export async function createCertificateTemplate(
  input: CertificateTemplateInput
) {
  const response = await authenticatedApiRequest<
    ApiResponse<CertificateTemplate>
  >("/api/v1/events/certificate-templates", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  })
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
