import type {
  PersonalDraft,
  OrganizationDraft,
  RegistrationDraft,
  RegistrationErrors,
} from "@/features/registration/types/registration"
import type { RegistrationOptions } from "@/features/registration/types/api"
import {
  isValidRegistrationPhone,
  registrationPhoneError,
} from "@/features/registration/lib/phone"

export function todayDate(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Thimphu",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date())
}
export const validEmail = (value: string) =>
  /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())
export const validPhone = isValidRegistrationPhone
export const validId = (value: string) =>
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)
function validateNames(draft: PersonalDraft): Record<string, string> {
  const errors: Record<string, string> = {}
  if (!draft.firstName.trim() || draft.firstName.trim().length > 100)
    errors.firstName = "Enter your first name (up to 100 characters)."
  if (draft.middleName.trim().length > 100)
    errors.middleName = "Middle name must be at most 100 characters."
  if (draft.lastName.trim().length > 100)
    errors.lastName = "Last name must be at most 100 characters."
  return errors
}
export function validatePersonal(draft: PersonalDraft): Record<string, string> {
  const errors = validateNames(draft)
  if (!draft.gender) errors.gender = "Select your gender."
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(draft.dateOfBirth) ||
    Number.isNaN(Date.parse(draft.dateOfBirth)) ||
    draft.dateOfBirth >= todayDate()
  )
    errors.dateOfBirth = "Enter a valid date of birth in the past."
  const phoneError = registrationPhoneError(draft.phone, draft.phoneCountry)
  if (phoneError) errors.phone = phoneError
  if (draft.qualification && !validId(draft.qualification))
    errors.qualification = "Select an available qualification."
  return errors
}
export function validateAccount(
  draft: PersonalDraft,
  mode: "new" | "existing"
): Record<string, string> {
  const errors: Record<string, string> = {}
  if (!validEmail(draft.email)) errors.email = "Enter a valid email address."
  if (!draft.password) errors.password = "Enter your password."
  if (mode === "new") {
    if (!/^[A-Za-z0-9_.-]{3,100}$/.test(draft.username))
      errors.username =
        "Use 3–100 letters, numbers, dots, underscores or hyphens."
    Object.assign(errors, validateNames(draft))
    if (draft.password.length < 12 || draft.password.length > 128)
      errors.password = "Use between 12 and 128 characters."
    if (!draft.confirmPassword || draft.confirmPassword !== draft.password)
      errors.confirmPassword = "Your passwords must match."
  }
  return errors
}
export function validateOrganization(
  draft: OrganizationDraft,
  request: boolean
): Record<string, string> {
  const errors: Record<string, string> = {}
  Object.assign(errors, validateGeography(draft))
  if (!request) {
    if (!validId(draft.organizationId))
      errors.organizationId = "Select an organization or request to add it."
  } else {
    if (!draft.organizationName.trim())
      errors.organizationName = "Enter the organization name."
    if (!validId(draft.organizationType))
      errors.organizationType = "Select an organization type."
    if (!draft.organizationAddress.trim())
      errors.organizationAddress = "Enter the organization address."
    if (draft.organizationEmail && !validEmail(draft.organizationEmail))
      errors.organizationEmail = "Enter a valid contact email."
    if (draft.organizationPhone) {
      const phoneError = registrationPhoneError(
        draft.organizationPhone,
        draft.organizationPhoneCountry
      )
      if (phoneError) errors.organizationPhone = phoneError
    }
  }
  return errors
}
export function validateGeography(
  draft: OrganizationDraft
): Record<string, string> {
  const errors: Record<string, string> = {}
  if (!validId(draft.country)) errors.country = "Select a country."
  if (draft.countryCode === "BT" && !validId(draft.dzongkhag))
    errors.dzongkhag = "Select an existing Dzongkhag."
  if (draft.gewog && (!validId(draft.gewog) || !draft.dzongkhag))
    errors.gewog = "Select a Gewog in your Dzongkhag."
  if (draft.chiwog && (!validId(draft.chiwog) || !draft.gewog))
    errors.chiwog = "Select a chiwog in your Gewog."
  return errors
}
export function consentRequired(
  policy: RegistrationOptions,
  birthDate: string
): boolean {
  if (policy.consent_policy === "NONE") return false
  if (policy.consent_policy === "ALL") return true
  if (!birthDate) return true
  const today = todayDate()
  const age =
    Number(today.slice(0, 4)) -
    Number(birthDate.slice(0, 4)) -
    Number(today.slice(5) < birthDate.slice(5))
  return age < policy.consent_age_threshold
}
export function validateStep(
  step: number,
  draft: RegistrationDraft,
  file: File | null,
  request: boolean,
  required: boolean,
  mode: "new" | "existing",
  independent = false
): RegistrationErrors {
  if (step === 0) {
    const errors = validatePersonal(draft)
    if (!errors.dateOfBirth) {
      const today = todayDate()
      const age =
        Number(today.slice(0, 4)) -
        Number(draft.dateOfBirth.slice(0, 4)) -
        Number(today.slice(5) < draft.dateOfBirth.slice(5))
      if (age < 8 || age > 24)
        errors.dateOfBirth =
          "Y-VIA volunteer registration is for young people aged 8–24."
    }
    return errors
  }
  if (step === 1)
    return independent
      ? validateGeography(draft)
      : validateOrganization(draft, request)
  if (step === 3) return validateAccount(draft, mode)
  const errors: RegistrationErrors = {}
  if (!validId(draft.volunteerTerm))
    errors.volunteerTerm = "Select an available volunteer term."
  if (required && !file) errors.consent = "Add a PDF consent form up to 10 MB."
  if (file) {
    if (!draft.guardianName.trim())
      errors.guardianName = "Enter the parent or guardian's name."
    if (!draft.guardianRelationship.trim())
      errors.guardianRelationship = "Enter their relationship to you."
    const phoneError = registrationPhoneError(
      draft.guardianPhone,
      draft.guardianPhoneCountry
    )
    if (phoneError) errors.guardianPhone = phoneError
    if (draft.guardianEmail && !validEmail(draft.guardianEmail))
      errors.guardianEmail = "Enter a valid guardian email."
  }
  return errors
}
