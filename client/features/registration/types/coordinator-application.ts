import type {
  OrganizationDraft,
  PersonalDraft,
} from "@/features/registration/types/registration"
export type CoordinatorKind = "cluster" | "dzongkhag"
export type ApplicationStep = "details" | "scope" | "application"
export type CoordinatorDraft = PersonalDraft &
  OrganizationDraft & {
    designation: string
    organizationAffiliationConfirmed: boolean
    reason: string
  }
export type ApplicationErrors = Partial<
  Record<
    | keyof CoordinatorDraft
    | "expressionOfInterest"
    | "pseaCertificate"
    | "registrationCertificate",
    string
  >
>
export type ApplicationDocuments = {
  organizationSupporting: File | null
  expressionOfInterest: File | null
  pseaCertificate: File | null
}

export type SavedCoordinatorFields = Omit<
  CoordinatorDraft,
  "username" | "email" | "password" | "confirmPassword"
>
export type SavedApplicationDraft = {
  id: string
  kind: CoordinatorKind
  version: number
  step: ApplicationStep | "review"
  data: SavedCoordinatorFields
  request_organization: boolean
  organization_request_id: string | null
  organization_supporting_file_id: string | null
  supporting_file_id: string | null
  psea_certificate_file_id: string | null
  file_names: Record<string, string>
  file_purposes?: Record<string, string>
  updated_at: string
}
export type SavedApplicationFiles = Partial<
  Record<keyof ApplicationDocuments, { id: string; name: string }>
>
