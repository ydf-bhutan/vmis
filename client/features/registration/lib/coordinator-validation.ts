import {
  validateAccount,
  validateOrganization,
  validatePersonal,
  validId,
  validateGeography,
} from "@/features/registration/lib/validation"
import type {
  AccountMode,
  ApplicationErrors,
  ApplicationStep,
  CoordinatorDraft,
  CoordinatorKind,
} from "@/features/registration/types/coordinator-application"
export function validateCoordinatorStep(
  step: ApplicationStep,
  draft: CoordinatorDraft,
  mode: AccountMode,
  kind: CoordinatorKind,
  request: boolean
): ApplicationErrors {
  if (step === "account") return validateAccount(draft, mode)
  if (step === "details") {
    const errors = validatePersonal(draft)
    if (!draft.designation.trim())
      errors.designation = "Enter your designation or position."
    return errors
  }
  if (step === "scope")
    return kind === "cluster"
      ? validateOrganization(draft, request)
      : draft.countryCode !== "BT"
        ? {
            country:
              "Dzongkhag coordination is available in Bhutan. Select Bhutan to apply.",
          }
        : validId(draft.dzongkhag) && validId(draft.country)
          ? {}
          : validateGeography(draft)
  if (step === "application" && !draft.reason.trim())
    return { reason: "Tell us why you would like to apply." }
  return {}
}
