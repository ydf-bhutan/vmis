import type { Portfolio } from "@/features/portfolios/types"
import type { RegistrationDraft } from "../types/registration"
import { profileDraft } from "./payloads"
import {
  BHUTAN_JURISDICTION_TYPES,
  BHUTAN_SUBDIVISION_TYPES,
} from "./bhutan-areas"

// Use server-owned IDs and names; an appointment is not proof of an affiliation.
export function accountDraft(details: Portfolio): Partial<RegistrationDraft> {
  const location = (codes: readonly string[]) =>
    details.location_path.find((row) => codes.includes(row.type_code ?? ""))
      ?.id ?? ""
  return {
    ...(details.profile ? profileDraft(details.profile) : {}),
    qualification: details.participation?.qualification_id ?? "",
    email: details.account.email,
    username: details.account.username,
    address: details.profile?.address_text ?? "",
    country: details.country?.id ?? "",
    countryCode: details.country?.is_bhutan ? "BT" : "",
    dzongkhag: location(["DZONGKHAG"]),
    gewog: location(BHUTAN_JURISDICTION_TYPES),
    chiwog: location(BHUTAN_SUBDIVISION_TYPES),
    organizationId: details.membership?.organization_id ?? "",
    organizationName: details.membership?.organization_name ?? "",
    motivation: details.participation?.motivation ?? "",
    password: "",
    confirmPassword: "",
  }
}
