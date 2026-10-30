import type { User } from "@/features/users/types/user"
import type { PersonalProfile } from "@/features/registration/types/api"

export type VolunteerProfile = {
  volunteer_term_id: string | null
  volunteer_term: string | null
  skills: string[]
  interests: string[]
  education_details: string | null
  motivation: string | null
}
export type AccountSettings = {
  account: User
  roles: { id: string; code: string; name: string }[]
  profile: PersonalProfile | null
  volunteer_profile: VolunteerProfile | null
  country: { id: string; name: string; iso2: string } | null
  location_path: {
    id: string
    name: string
    type_code: string
    type_name: string
  }[]
  membership: {
    organization_id: string
    organization_name: string
    status: string
  } | null
  email_verified_at: string | null
  last_login_at: string | null
  password_changed_at: string | null
  created_at: string
}
export type PersonalProfileInput = Partial<PersonalProfile> & {
  username?: string
}
