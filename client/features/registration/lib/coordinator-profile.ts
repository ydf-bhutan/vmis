import type { PersonalProfile } from "../types/api"

export function missingCoordinatorProfileFields(
  profile: PersonalProfile | null
) {
  return [
    ["first name", profile?.first_name],
    ["date of birth", profile?.date_of_birth],
    ["gender", profile?.gender],
    ["phone number", profile?.phone],
  ]
    .filter(([, value]) => !value?.trim())
    .map(([label]) => label as string)
}
