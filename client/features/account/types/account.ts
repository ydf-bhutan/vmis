import type { User } from "@/features/users/types/user"
import type { PersonalProfile } from "@/features/registration/types/api"

// Compatibility name for the retired account term editor.
export type { ProgrammeProfile as VolunteerProfile } from "@/features/portfolios/types"
export type AccountSettings = {
  account: User
  roles: { id: string; code: string; name: string }[]
  email_verified_at: string | null
  last_login_at: string | null
  password_changed_at: string | null
  created_at: string
  /** Nobody else can administer VMIS, so this account cannot be deleted. */
  is_only_administrator?: boolean
}
export type PersonalProfileInput = Partial<PersonalProfile> & {
  username?: string
}
