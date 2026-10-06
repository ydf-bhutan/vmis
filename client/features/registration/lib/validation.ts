import type {
  PersonalDraft,
  OrganizationDraft,
  RegistrationDraft,
  RegistrationErrors,
} from "@/features/registration/types/registration"
import type { RegistrationOptions } from "@/features/registration/types/api"
import { isPossibleRegistrationPhone } from "@/features/registration/lib/phone"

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
export const validPhone = isPossibleRegistrationPhone
export const validId = (value: string) =>
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)
export function validatePersonal(draft: PersonalDraft): Record<string, string> {
  const errors: Record<string, string> = {}
  if (!draft.firstName.trim() || draft.firstName.trim().length > 100)
    errors.firstName = "Enter your first name (up to 100 characters)."
  if (!draft.lastName.trim() || draft.lastName.trim().length > 100)
    errors.lastName = "Enter your last name (up to 100 characters)."
  if (!draft.gender) errors.gender = "Select your gender."
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(draft.dateOfBirth) ||
    Number.isNaN(Date.parse(draft.dateOfBirth)) ||
    draft.dateOfBirth >= todayDate()
  )
    errors.dateOfBirth = "Enter a valid date of birth in the past."
  if (!validPhone(draft.phone)) errors.phone = "Enter a valid phone number."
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
    if (!draft.firstName.trim()) errors.firstName = "Enter your first name."
    if (!draft.lastName.trim()) errors.lastName = "Enter your last name."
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
  if (!validId(draft.dzongkhag))
    errors.dzongkhag = "Select an existing Dzongkhag."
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
    if (draft.organizationPhone && !validPhone(draft.organizationPhone))
      errors.organizationPhone = "Enter a valid contact number."
  }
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
      ? validId(draft.dzongkhag)
        ? {}
        : { dzongkhag: "Select an existing Dzongkhag." }
      : validateOrganization(draft, request)
  if (step === 3) return validateAccount(draft, mode)
  const errors: RegistrationErrors = {}
  if (!draft.volunteerTerm) errors.volunteerTerm = "Select a volunteer term."
  if (required && !file) errors.consent = "Add a PDF consent form up to 10 MB."
  if (file) {
    if (!draft.guardianName.trim())
      errors.guardianName = "Enter the parent or guardian's name."
    if (!draft.guardianRelationship.trim())
      errors.guardianRelationship = "Enter their relationship to you."
    if (!validPhone(draft.guardianPhone))
      errors.guardianPhone = "Enter a valid guardian phone number."
    if (draft.guardianEmail && !validEmail(draft.guardianEmail))
      errors.guardianEmail = "Enter a valid guardian email."
  }
  return errors
}
