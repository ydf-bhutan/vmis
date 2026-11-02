import type { Portfolio } from "@/features/portfolios/types"
import type { RegistrationDraft } from "../types/registration"
import { profileDraft } from "./payloads"

// Use server-owned IDs and names; an appointment is not proof of an affiliation.
export function accountDraft(details: Portfolio): Partial<RegistrationDraft> {
  const location = (code: string) =>
    details.location_path.find((row) => row.type_code === code)?.id ?? ""
  return {
    ...(details.profile ? profileDraft(details.profile) : {}),
    qualification: details.participation?.qualification_id ?? "",
    email: details.account.email,
    username: details.account.username,
    address: details.profile?.address_text ?? "",
    country: details.country?.id ?? "",
    countryCode: details.country?.iso2 ?? "",
    dzongkhag: location("DZONGKHAG"),
    gewog: location("GEWOG"),
    chiwog: location("CHIWOG"),
    organizationId: details.membership?.organization_id ?? "",
    organizationName: details.membership?.organization_name ?? "",
    volunteerTerm: details.participation?.volunteer_term_id ?? "",
    motivation: details.participation?.motivation ?? "",
    password: "",
    confirmPassword: "",
  }
}
