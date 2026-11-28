import { emptyOrganizationDetails } from "@/features/organizations/types/details"
import type { CountryCode } from "libphonenumber-js/max"
import type { OrganizationDraft } from "@/features/registration/types/registration"
import { profileDraft } from "@/features/registration/lib/payloads"
import { phoneCountries } from "@/features/registration/lib/phone"
import {
  countryForPhone,
  registrationPhoneError,
} from "@/features/registration/lib/phone"
import { validEmail } from "@/features/registration/lib/validation"
import type { OwnerConsent } from "../api"
import { initialDraft } from "@/features/registration/data/registration-options"
import {
  validatePersonal,
  validateOrganization,
  validId,
} from "@/features/registration/lib/validation"
import type { Portfolio } from "../types"

export type SetupTab = "personal" | "organization" | "consent" | "review"
export type SetupConsent = {
  guardianName: string
  guardianRelationship: string
  guardianPhone: string
  guardianPhoneCountry: CountryCode
  guardianEmail: string
  currentConsentId: string | null
  currentConsentUpdatedAt: string | null
}
export function initialConsent(current?: OwnerConsent | null): SetupConsent {
  return {
    guardianName: current?.guardian_name ?? "",
    guardianRelationship: current?.guardian_relationship ?? "",
    guardianPhone: current?.guardian_phone ?? "",
    guardianPhoneCountry: countryForPhone(current?.guardian_phone ?? ""),
    guardianEmail: current?.guardian_email ?? "",
    currentConsentId: current?.id ?? null,
    currentConsentUpdatedAt: current?.updated_at ?? null,
  }
}
export function setupConsentErrors(
  value: SetupConsent,
  required: boolean,
  current: OwnerConsent | null,
  hasFile: boolean
) {
  const errors: Record<string, string> = {}
  if (
    !required ||
    current?.status === "PENDING" ||
    current?.status === "VERIFIED"
  )
    return errors
  if (!value.guardianName.trim())
    errors.guardianName = "Enter the guardian's name."
  if (!value.guardianRelationship.trim())
    errors.guardianRelationship = "Enter your relationship."
  const phone = registrationPhoneError(
    value.guardianPhone,
    value.guardianPhoneCountry
  )
  if (phone) errors.guardianPhone = phone
  if (value.guardianEmail.trim() && !validEmail(value.guardianEmail.trim()))
    errors.guardianEmail = "Enter a valid email address."
  if (!hasFile && current?.status !== "REVISION_REQUIRED")
    errors.document = "Upload the signed guardian consent form."
  return errors
}
export type SetupPersonal = {
  firstName: string
  middleName: string
  lastName: string
  cid: string
  nationalityCountryId: string
  cidStatus: string
  dateOfBirth: string
  gender: string
  phone: string
  phoneCountry: CountryCode
  highestQualificationId: string
  highestQualificationName: string
  maritalStatus: string
  country: string
  locationId: string
  address: string
  bio: string
}
export type OrganizationRequestLocation = Pick<
  OrganizationDraft,
  "country" | "countryCode" | "dzongkhag" | "gewog" | "chiwog"
>
export type SetupOrganization = Omit<
  OrganizationDraft,
  "country" | "countryCode" | "dzongkhag" | "gewog" | "chiwog"
> & {
  applicationMessageHtml: string
  mode: "existing" | "request" | "pending" | "independent"
  requestLocation?: OrganizationRequestLocation | null
}
export function organizationRequestDraft(
  value: SetupOrganization
): OrganizationDraft {
  return {
    ...value,
    country: "",
    countryCode: "",
    dzongkhag: "",
    gewog: "",
    chiwog: "",
    ...value.requestLocation,
  }
}
export type SetupData = {
  personal: SetupPersonal
  organization: SetupOrganization
  consent?: SetupConsent | null
}
export type SetupDraft = {
  id: string
  version: number
  step: SetupTab
  data: SetupData
  organization_request_id: string | null
  supporting_file_id: string | null
  supporting_file_name: string | null
  supporting_file_purpose?: string | null
  organization_logo_file_id?: string | null
  organization_logo_file_name?: string | null
  consent_file_id?: string | null
  consent_file_name?: string | null
}
export type SetupDraftInput = Pick<
  SetupDraft,
  | "version"
  | "step"
  | "data"
  | "organization_request_id"
  | "supporting_file_id"
  | "organization_logo_file_id"
  | "consent_file_id"
> & { join_volunteer?: boolean }

export function initialSetup(data: Portfolio): SetupData {
  const p = data.profile ? profileDraft(data.profile) : null
  return {
    personal: {
      firstName: data.account.first_name ?? p?.firstName ?? "",
      middleName: data.account.middle_name ?? p?.middleName ?? "",
      lastName: data.account.last_name ?? p?.lastName ?? "",
      cid: data.profile?.cid ?? "",
      nationalityCountryId: data.profile?.nationality_country_id ?? "",
      cidStatus: data.profile?.cid_status ?? "",
      dateOfBirth: p?.dateOfBirth ?? "",
      gender: p?.gender ?? "",
      phone: p?.phone ?? "",
      phoneCountry: p?.phoneCountry ?? "BT",
      highestQualificationId: data.participation?.qualification_id ?? "",
      highestQualificationName: data.participation?.qualification ?? "",
      maritalStatus: p?.maritalStatus ?? "",
      country: data.country?.id ?? "",
      locationId: data.profile?.location_id ?? "",
      address: data.profile?.address_text ?? "",
      bio: data.profile?.bio ?? data.participation?.motivation ?? p?.bio ?? "",
    },
    organization: {
      mode:
        data.organization_setup?.pending_request_id && !data.membership
          ? "pending"
          : "existing",
      organizationId: data.membership?.organization_id ?? "",
      organizationName:
        data.membership?.organization_name ??
        data.organization_setup?.pending_request_name ??
        "",
      organizationType: "",
      organizationLogoFileId: "",
      organizationEmail: "",
      organizationPhone: "",
      organizationPhoneCountry: "BT",
      applicationMessageHtml: "",
      ...emptyOrganizationDetails,
    },
  }
}

export function validPhoneCountry(value: CountryCode): CountryCode {
  return phoneCountries.some((item) => item.country === value) ? value : "BT"
}

export function setupErrors(
  data: SetupData,
  organizationOptional: boolean,
  requestId: string | null
) {
  const personal = validatePersonal({ ...initialDraft, ...data.personal })
  if (!data.personal.nationalityCountryId)
    personal.nationality = "Select your nationality country."
  if (data.personal.cid && !/^[0-9]{11}$/.test(data.personal.cid))
    personal.cid = "Enter an 11-digit CID number."
  const org = data.organization
  const organization: Record<string, string> =
    org.mode === "existing"
      ? validId(org.organizationId)
        ? {}
        : !org.organizationId && organizationOptional
          ? {}
          : {
              organizationId:
                "Select an organization / institution or request to add it.",
            }
      : org.mode === "request"
        ? validateOrganization(organizationRequestDraft(org), true)
        : org.mode === "pending"
          ? requestId
            ? {}
            : {
                organizationId:
                  "Your organization / institution request is unavailable. Select an organization / institution.",
              }
          : organizationOptional
            ? {}
            : {
                organizationId:
                  "Select an organization / institution to continue.",
              }
  return { personal, organization }
}
