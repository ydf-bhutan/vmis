export type ManagedUserStatus = "ACTIVE" | "INACTIVE" | "PENDING"
export type ApiManagedUserStatus =
  "PENDING" | "ACTIVE" | "SUSPENDED" | "DEACTIVATED"
export type ApiManagedUser = {
  id: string
  email: string
  username: string
  status: ApiManagedUserStatus
  first_name: string | null
  last_name: string | null
  full_name: string | null
  avatar_file_id?: string | null
  roles: { id: string; code: string; name: string }[]
  can_view_volunteer_profile?: boolean
  can_view_coordinator_profile?: boolean
  can_manage_profile?: boolean
  permissions: string[]
  invitation_status: "PENDING" | "ACCEPTED" | "NOT_APPLICABLE"
  email_verified_at: string | null
  last_login_at: string | null
  created_at: string
  updated_at: string
}
export type CreateApiUserInput = {
  email: string
  username?: string | null
  first_name: string
  last_name: string | null
  role_id: string
}
export type UpdateApiUserInput = Omit<CreateApiUserInput, "role_id"> & {
  role_id?: string | null
}
export type ManagedUsersParams = {
  page?: number
  pageSize?: number
  search?: string
  status?: ApiManagedUserStatus
  roleId?: string
}
export type ManagedUser = {
  id: string
  fullName: string
  avatarFileId?: string | null
  firstName: string
  lastName: string
  username: string
  email: string
  role: string
  status: ManagedUserStatus
  apiStatus?: ApiManagedUserStatus
  roleCodes?: string[]
  roles?: { code: string; name: string }[]
  canViewVolunteerProfile?: boolean
  canViewCoordinatorProfile?: boolean
  canManageProfile?: boolean
  createdAt?: string
  emailVerifiedAt?: string | null
  activationSent: string
  lastLogin: string
}
export type ManagedUserInput = {
  firstName: string
  lastName: string
  username: string
  email: string
  role: string
}
