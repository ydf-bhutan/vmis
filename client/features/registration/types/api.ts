import type { OrganizationDetails } from "@/features/organizations/types/details"
export type DirectoryItem = { id: string; name: string }
export type RegistrationCountry = DirectoryItem & {
  is_bhutan: boolean
  structured_locations_enabled: boolean
}
export type Organization = DirectoryItem &
  OrganizationDetails & {
    logo_file_id?: string | null
    country_id: string | null
    location_id: string | null
    organization_type_id: string
    status: string
  }
export type RegistrationOptions = {
  allow_public_registration: boolean
  consent_policy: "ALL" | "UNDER_AGE" | "NONE"
  consent_age_threshold: number
  allow_independent_volunteers: boolean
  membership_requires_verification: boolean
  coordinator_documents_required: boolean
  coordinator_email_verification_required: boolean
  area_can_review_organizations: boolean
}
export type PersonalProfile = {
  cid?: string | null
  nationality_country_id?: string | null
  cid_status?: string | null
  address_text: string | null
  country_id: string | null
  first_name: string | null
  last_name: string | null
  date_of_birth: string | null
  gender: string | null
  phone: string | null
  location_id: string | null
  marital_status: string | null
  bio?: string | null
}
export type OnboardingStatus = {
  account: { created: boolean; email_verified: boolean }
  volunteer: {
    volunteer_role: boolean
    participation_basis?: "VOLUNTEER" | "STAFF" | null
    application_status?: "PENDING" | "APPROVED" | "REJECTED" | null
    application_review_comment?: string | null
    profile_complete?: boolean
    consent_required?: boolean
    consent_status: string | null
    organization_membership_status: string | null
    eligible_for_participation: boolean
    blocking_reasons: string[]
  }
  coordinator_applications?: Application[]
}
export type SavedRecord = { id: string; status: string }
export type OrganizationRequest = SavedRecord &
  OrganizationDetails & {
    logo_file_id?: string | null
    country_id: string | null
    organization_name: string
    organization_type_id: string
    location_id: string | null
    approved_organization_id: string | null
    email: string | null
    phone: string | null
    supporting_file_id: string | null
  }
export type PseaStatus =
  "PENDING" | "APPROVED" | "REVISION_REQUIRED" | "REJECTED"

export type ApplicationSummary = SavedRecord & {
  application_type: Application["application_type"]
  submitted_at: string
  has_psea_certificate: boolean
  psea_status: PseaStatus | null
}
export type Application = SavedRecord & {
  application_type: "ORGANIZATION" | "ADMINISTRATIVE_AREA"
  organization_id: string | null
  organization_registration_request_id: string | null
  administrative_area_id: string | null
  reason: string
  designation: string | null
  organization_affiliation_confirmed: boolean | null
  supporting_file_id: string
  psea_certificate_file_id: string | null
  psea_status: PseaStatus | null
  psea_review_comment: string | null
  psea_version: number
  submitted_at?: string
  updated_at?: string
  review_comment?: string | null
}
export type Membership = SavedRecord & {
  organization_id: string
  is_primary: boolean
}
export type Consent = SavedRecord & {
  review_comment_html?: string | null
  document_file_id: string
  guardian_name?: string
  guardian_relationship?: string
  guardian_phone?: string
  guardian_email?: string | null
  review_comment?: string | null
}
export type AccountInput = {
  username?: string
  email: string
  password: string
  first_name: string
  last_name?: string | null
}
export type Verification = {
  verification_id: string | null
  sign_in_required?: boolean
  email_verified: boolean
  delivery_status: string
  expires_at: string | null
  resend_available_at: string | null
}
