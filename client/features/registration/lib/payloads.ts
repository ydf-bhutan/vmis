import { organizationDetailsPayload } from "@/features/organizations/types/details"
import type {
  OrganizationDraft,
  PersonalDraft,
} from "@/features/registration/types/registration"
import type { PersonalProfile } from "@/features/registration/types/api"
import { countryForPhone, phoneForApi } from "@/features/registration/lib/phone"
const genders: Record<string, string> = {
  Male: "MALE",
  Female: "FEMALE",
  Other: "OTHER",
  "Prefer not to say": "PREFER_NOT_TO_SAY",
}
export function personalPayload(draft: PersonalDraft & OrganizationDraft) {
  return {
    gender: genders[draft.gender],
    date_of_birth: draft.dateOfBirth,
    phone: phoneForApi(draft.phone),
    country_id: draft.country,
    location_id:
      draft.countryCode === "BT"
        ? draft.chiwog || draft.gewog || draft.dzongkhag || null
        : null,
    marital_status: draft.maritalStatus || null,
  }
}
export function profileDraft(
  profile: PersonalProfile
): Partial<PersonalDraft> & { bio: string } {
  return {
    firstName: profile.first_name ?? "",
    middleName: profile.middle_name ?? "",
    lastName: profile.last_name ?? "",
    dateOfBirth: profile.date_of_birth ?? "",
    gender:
      Object.entries(genders).find(
        ([, code]) => code === profile.gender
      )?.[0] ?? "",
    phone: profile.phone ?? "",
    phoneCountry: countryForPhone(profile.phone ?? ""),
    maritalStatus: profile.marital_status ?? "",
    bio: profile.bio ?? "",
  }
}
export function organizationPayload(
  draft: OrganizationDraft,
  supportingId?: string
) {
  return {
    organization_name: draft.organizationName.trim(),
    organization_type_id: draft.organizationType,
    country_id: draft.country,
    location_id:
      draft.countryCode === "BT"
        ? draft.chiwog || draft.gewog || draft.dzongkhag || null
        : null,
    logo_file_id: draft.organizationLogoFileId || null,
    email: draft.organizationEmail.trim() || null,
    phone: phoneForApi(draft.organizationPhone) || null,
    ...organizationDetailsPayload(draft, supportingId),
  }
}
