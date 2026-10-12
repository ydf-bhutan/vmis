import type {
  OrganizationDraft,
  PersonalDraft,
} from "@/features/registration/types/registration"
export type CoordinatorKind = "cluster" | "dzongkhag"
export type AccountMode = "new" | "existing"
export type ApplicationStep =
  "account" | "verification" | "details" | "scope" | "application"
export type CoordinatorDraft = PersonalDraft &
  OrganizationDraft & {
    designation: string
    reason: string
    experience: string
  }
export type ApplicationErrors = Partial<
  Record<keyof CoordinatorDraft | "expressionOfInterest", string>
>
export type ApplicationDocuments = {
  organizationSupporting: File | null
  expressionOfInterest: File | null
  pseaCertificate: File | null
}
