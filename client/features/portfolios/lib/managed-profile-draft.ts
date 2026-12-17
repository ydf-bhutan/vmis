import type { CountryCode } from "libphonenumber-js/max"
import type { PersonalProfileInput } from "@/features/account/types/account"
import {
  countryForPhone,
  phoneForApi,
  registrationPhoneError,
} from "@/features/registration/lib/phone"
import type { ManagedPortfolioInput } from "../api"
import type { Portfolio } from "../types"
import { programmeDraft, programmeInput } from "./programme-draft"

export function managedProfileDraft(data: Portfolio) {
  const p = data.profile
  return {
    personal: {
      nationality_country_id: p?.nationality_country_id ?? "",
      cid_status: p?.cid_status ?? "",
      cid: p?.cid ?? "",
      date_of_birth: p?.date_of_birth ?? "",
      gender: p?.gender ?? "",
      phone: p?.phone ?? "",
      marital_status: p?.marital_status ?? "",
      country_id: p?.country_id ?? "",
      location_id: p?.location_id ?? "",
      address_text: p?.address_text ?? "",
      bio: p?.bio ?? "",
    },
    programme: programmeDraft(data),
    phoneCountry: countryForPhone(p?.phone ?? "") as CountryCode,
  }
}
export type ManagedProfileDraft = ReturnType<typeof managedProfileDraft>

function today() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Thimphu",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date())
}

/** Validate and send only what changed, so an incomplete profile stays editable. */
export function managedProfileInput(
  data: Portfolio,
  draft: ManagedProfileDraft,
  bhutanese: boolean
): { errors: Record<string, string>; input: ManagedPortfolioInput | null } {
  const original = managedProfileDraft(data)
  const errors: Record<string, string> = {}
  const next = { ...draft.personal, phone: phoneForApi(draft.personal.phone) }
  const personal: PersonalProfileInput = {}
  for (const key of Object.keys(next) as (keyof typeof next)[]) {
    const value = next[key].trim()
    if (value !== original.personal[key])
      Object.assign(personal, { [key]: value || null })
  }
  if (
    "nationality_country_id" in personal ||
    "cid_status" in personal ||
    "cid" in personal
  ) {
    if (!next.nationality_country_id)
      errors.nationality = "Select a nationality."
    else if (bhutanese && !next.cid_status)
      errors.cidStatus = "Select whether this person has a CID."
    else if (
      bhutanese &&
      next.cid_status === "HAS_CID" &&
      !/^[0-9]{11}$/.test(next.cid.trim())
    )
      errors.cid = "Enter an 11-digit CID number."
  }
  if ("date_of_birth" in personal) {
    if (!next.date_of_birth)
      errors.date_of_birth = "Date of birth cannot be cleared."
    else if (next.date_of_birth >= today())
      errors.date_of_birth = "Date of birth must be in the past."
  }
  if ("phone" in personal && next.phone) {
    const error = registrationPhoneError(
      draft.personal.phone,
      draft.phoneCountry
    )
    if (error) errors.phone = error
  }
  const participation =
    JSON.stringify(draft.programme) === JSON.stringify(original.programme)
      ? undefined
      : programmeInput(data, draft.programme)
  const input = {
    ...(Object.keys(personal).length ? { personal } : {}),
    ...(participation ? { participation } : {}),
  }
  return { errors, input: Object.keys(input).length ? input : null }
}
