import {
  validateOrganization,
  validId,
  validateGeography,
} from "@/features/registration/lib/validation"
import type {
  ApplicationErrors,
  ApplicationStep,
  CoordinatorDraft,
  CoordinatorKind,
} from "@/features/registration/types/coordinator-application"
export function validateCoordinatorStep(
  step: ApplicationStep,
  draft: CoordinatorDraft,
  kind: CoordinatorKind,
  request: boolean,
  hasCertificate = false
): ApplicationErrors {
  if (step === "details") {
    const errors: ApplicationErrors = {}
    if (!draft.designation.trim())
      errors.designation = "Enter your designation or position."
    return errors
  }
  if (
    step === "scope" &&
    kind === "cluster" &&
    request &&
    draft.registrationStatus === "REGISTERED" &&
    !hasCertificate
  )
    return {
      ...validateOrganization(draft, request),
      registrationCertificate: "Upload the registration certificate.",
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
