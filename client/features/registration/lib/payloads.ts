import type {
  OrganizationDraft,
  PersonalDraft,
} from "@/features/registration/types/registration"
import type { PersonalProfile } from "@/features/registration/types/api"
import { phoneForApi } from "@/features/registration/lib/phone"
const genders: Record<string, string> = {
  Male: "MALE",
  Female: "FEMALE",
  Other: "OTHER",
  "Prefer not to say": "PREFER_NOT_TO_SAY",
}
export function personalPayload(draft: PersonalDraft, location: string) {
  return {
    first_name: draft.firstName.trim(),
    last_name: draft.lastName.trim(),
    gender: genders[draft.gender],
    date_of_birth: draft.dateOfBirth,
    phone: phoneForApi(draft.phone),
    location_id: location,
    marital_status: draft.maritalStatus || null,
    qualification: draft.qualification || null,
  }
}
export function profileDraft(profile: PersonalProfile): Partial<PersonalDraft> {
  return {
    firstName: profile.first_name,
    lastName: profile.last_name,
    dateOfBirth: profile.date_of_birth ?? "",
    gender:
      Object.entries(genders).find(
        ([, code]) => code === profile.gender
      )?.[0] ?? "",
    phone: profile.phone ?? "",
    maritalStatus: profile.marital_status ?? "",
    qualification: profile.qualification ?? "",
  }
}
export function organizationPayload(
  draft: OrganizationDraft,
  supportingId?: string
) {
  return {
    organization_name: draft.organizationName.trim(),
    organization_type_id: draft.organizationType,
    location_id: draft.dzongkhag,
    address_text: draft.organizationAddress.trim(),
    email: draft.organizationEmail.trim() || null,
    phone: phoneForApi(draft.organizationPhone) || null,
    registration_number: draft.referenceNumber.trim() || null,
    supporting_file_id: supportingId ?? null,
  }
}
