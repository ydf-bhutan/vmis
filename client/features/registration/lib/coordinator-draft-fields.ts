import type {
  CoordinatorDraft,
  SavedCoordinatorFields,
} from "../types/coordinator-application"

// Explicit allowlist matches CoordinatorDraftFields on the server.
const draftKeys = [
  "firstName",
  "middleName",
  "lastName",
  "gender",
  "dateOfBirth",
  "phone",
  "phoneCountry",
  "maritalStatus",
  "qualification",
  "designation",
  "organizationAffiliationConfirmed",
  "country",
  "countryCode",
  "dzongkhag",
  "gewog",
  "chiwog",
  "organizationId",
  "organizationName",
  "organizationType",
  "organizationEmail",
  "organizationPhone",
  "organizationPhoneCountry",
  "organizationLogoFileId",
  "organizationYearOfEstablishment",
  "organizationAcronym",
  "organizationWebsite",
  "organizationVision",
  "organizationMission",
  "registrationStatus",
  "registrationExemptionReason",
  "reason",
] as const satisfies readonly (keyof SavedCoordinatorFields)[]

export function coordinatorDraftFields(
  draft: CoordinatorDraft
): SavedCoordinatorFields {
  return Object.fromEntries(
    draftKeys.map((key) => [key, draft[key]])
  ) as SavedCoordinatorFields
}
