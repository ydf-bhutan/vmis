import type { CountryCode } from "libphonenumber-js/max"

export type PersonalDraft = {
  firstName: string
  middleName: string
  lastName: string
  gender: string
  dateOfBirth: string
  phone: string
  phoneCountry: CountryCode
  maritalStatus: string
  qualification: string
  username: string
  email: string
  password: string
  confirmPassword: string
}
import type { OrganizationDetailsDraft } from "@/features/organizations/types/details"

export type OrganizationDraft = OrganizationDetailsDraft & {
  country: string
  countryCode: string
  dzongkhag: string
  gewog: string
  chiwog: string
  organizationId: string
  organizationName: string
  organizationType: string
  organizationLogoFileId: string
  organizationEmail: string
  organizationPhone: string
  organizationPhoneCountry: CountryCode
  referenceNumber: string
}
export type RegistrationDraft = PersonalDraft &
  OrganizationDraft & {
    address: string
    volunteerTerm: string
    motivation: string
    guardianName: string
    guardianRelationship: string
    guardianPhone: string
    guardianPhoneCountry: CountryCode
    guardianEmail: string
  }
export type RegistrationErrors = Partial<
  Record<
    keyof RegistrationDraft | "consent" | "registrationCertificate",
    string
  >
>
