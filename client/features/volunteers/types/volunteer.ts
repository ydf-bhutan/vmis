import type { PersonalProfile } from "@/features/registration/types/api"
export type Volunteer = {
  user_id: string
  full_name?: string | null
  avatar_file_id?: string | null
  username: string
  first_name: string | null
  last_name: string | null
  account_status: string
  verified_volunteer_hours?: string | number | null
  verified_coordinator_hours?: string | number | null
  organization_name?: string | null
  location_name?: string | null
}
export type VolunteerDetail = Volunteer & {
  profile:
    | (Omit<PersonalProfile, "first_name" | "last_name"> & {
        user_id: string
        first_name: string | null
        last_name: string | null
      })
    | null
  volunteering: {
    qualification: string | null
    skills: string[]
    education_details: string | null
    motivation: string | null
  } | null
  eligibility: {
    account_active: boolean
    email_verified: boolean
    volunteer_role: boolean
    participation_basis?: "VOLUNTEER" | "STAFF" | null
    profile_complete: boolean
    age: number | null
    organization_membership_status: string | null
    consent_required: boolean
    consent_status: string | null
    eligible_for_participation: boolean
    blocking_reasons: string[]
  }
}

export type ReviewApplicant = VolunteerDetail & {
  avatar_file_id?: string | null
  email: string
  country_name: string | null
  address_path: string[]
}
