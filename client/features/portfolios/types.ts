export type ProgrammeProfile = {
  qualification_id: string | null
  qualification: string | null
  skills: string[]
  education_details: string | null
  motivation: string | null
}

import type { User } from "@/features/users/types/user"
import type { PersonalProfile } from "@/features/registration/types/api"
import type { OnboardingStatus } from "@/features/registration/types/api"
import type { ApprovedRecord } from "@/features/portfolio-records/api"

export type CompleteProfileInput = {
  personal: Partial<PersonalProfile> & {
    first_name: string
    date_of_birth: string
    gender: string
    phone: string
  }
  participation?: Partial<Omit<ProgrammeProfile, "qualification">>
}

export type Portfolio = {
  has_coordinator_contributions?: boolean
  can_view_account?: boolean
  volunteer_hours?: {
    verified: string | number
    pending: string | number
    coordinator?: string | number
    combined?: string | number
  } | null
  approved_records?: ApprovedRecord[]
  profile_records?: ApprovedRecord[]
  account: User
  roles: { id: string; code: string; name: string }[]
  profile: PersonalProfile | null
  participation: ProgrammeProfile | null
  country: { id: string; name: string; is_bhutan: boolean } | null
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
  organization_setup?: {
    complete: boolean
    required: boolean
    pending_request_id: string | null
    pending_request_name: string | null
  }
  eligibility: OnboardingStatus["volunteer"] & { email_verified: boolean }
  organization_assignments: {
    organization_id?: string | null
    id: string
    scope_name: string
    is_current: boolean
    is_active: boolean
    started_at: string
    ended_at: string | null
  }[]
  administrative_area_assignments: {
    id: string
    scope_name: string
    is_current: boolean
    is_active: boolean
    started_at: string
    ended_at: string | null
  }[]
}
