import { organizationDetailsSchema } from "../schemas/organization-details-schema"
import { zodFieldErrors } from "@/lib/api/form-errors"
export type OrganizationDetails = {
  year_of_establishment?: number | null
  acronym?: string | null
  website_url?: string | null
  vision?: string | null
  mission?: string | null
  registration_status?: "REGISTERED" | "NOT_REGISTERED" | "EXEMPT" | null
  registration_exemption_reason?: string | null
  registration_certificate_file_id?: string | null
}

export const emptyOrganizationDetails = {
  organizationYearOfEstablishment: "",
  organizationAcronym: "",
  organizationWebsite: "",
  organizationVision: "",
  organizationMission: "",
  registrationStatus: "",
  registrationExemptionReason: "",
}

export type OrganizationDetailsDraft = typeof emptyOrganizationDetails & {
  referenceNumber: string
}

export const registrationStatusOptions = [
  { value: "REGISTERED", label: "Registered" },
  { value: "NOT_REGISTERED", label: "Not registered" },
  { value: "EXEMPT", label: "Registration not required" },
] as const

export function registrationStatusLabel(status?: string | null) {
  return (
    registrationStatusOptions.find((item) => item.value === status)?.label ??
    "Not provided"
  )
}

export function organizationDetailsDraft(row: OrganizationDetails) {
  return {
    organizationYearOfEstablishment: String(row.year_of_establishment ?? ""),
    organizationAcronym: row.acronym ?? "",
    organizationWebsite: row.website_url ?? "",
    organizationVision: row.vision ?? "",
    organizationMission: row.mission ?? "",
    registrationStatus: row.registration_status ?? "",
    registrationExemptionReason: row.registration_exemption_reason ?? "",
  }
}

export function organizationDetailsPayload(
  draft: OrganizationDetailsDraft,
  certificate?: string | null
) {
  return {
    year_of_establishment: draft.organizationYearOfEstablishment?.trim()
      ? Number(draft.organizationYearOfEstablishment)
      : null,
    acronym: draft.organizationAcronym?.trim() || null,
    website_url: normalizedWebsite(draft.organizationWebsite),
    vision: draft.organizationVision?.trim() || null,
    mission: draft.organizationMission?.trim() || null,
    registration_status: draft.registrationStatus,
    registration_exemption_reason:
      draft.registrationStatus === "EXEMPT"
        ? draft.registrationExemptionReason?.trim() || null
        : null,
    registration_number:
      draft.registrationStatus === "REGISTERED"
        ? draft.referenceNumber.trim() || null
        : null,
    registration_certificate_file_id:
      draft.registrationStatus === "REGISTERED" ? certificate || null : null,
  }
}

export function organizationDetailsErrors(
  draft: OrganizationDetailsDraft
): Record<string, string> {
  const result = organizationDetailsSchema.safeParse(draft)
  return result.success ? {} : zodFieldErrors(result.error)
}

function normalizedWebsite(value?: string) {
  if (!value?.trim()) return null
  try {
    return new URL(value.trim()).href
  } catch {
    return value.trim()
  }
}

export const organizationDraftErrorAliases: Record<string, string> = {
  organization_name: "organizationName",
  name: "organizationName",
  organization_type_id: "organizationType",
  year_of_establishment: "organizationYearOfEstablishment",
  acronym: "organizationAcronym",
  website_url: "organizationWebsite",
  vision: "organizationVision",
  mission: "organizationMission",
  registration_status: "registrationStatus",
  registration_exemption_reason: "registrationExemptionReason",
  registration_number: "referenceNumber",
  registration_certificate_file_id: "registrationCertificate",
  email: "organizationEmail",
  phone: "organizationPhone",
  country_id: "country",
  location_id: "dzongkhag",
  logo_file_id: "organizationLogoFileId",
}
export function clearChangedOrganizationErrors(
  errors: Record<string, string>,
  before: Record<string, unknown>,
  after: Record<string, unknown>
) {
  const next = { ...errors }
  for (const name of Object.keys(next))
    if (before[name] !== after[name]) delete next[name]
  if (before.registrationStatus !== after.registrationStatus) {
    delete next.registrationCertificate
    delete next.referenceNumber
    delete next.registrationExemptionReason
  }
  return next
}

export const organizationAdminErrorAliases: Record<string, string> = {
  ...organizationDraftErrorAliases,
  name: "name",
  organization_type_id: "organization_type_id",
  email: "email",
  phone: "phone",
  country_id: "country_id",
  location_id: "location_id",
}
