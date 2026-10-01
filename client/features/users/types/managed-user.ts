export type ManagedUserStatus = "ACTIVE" | "INACTIVE" | "PENDING"

export type ApiManagedUserStatus = "PENDING" | "ACTIVE" | "SUSPENDED" | "DEACTIVATED"

export type ApiManagedUser = {
  id: string
  email: string
  username: string
  status: ApiManagedUserStatus
  first_name: string
  middle_name: string | null
  last_name: string
  phone: string | null
  roles: { id: string; code: string; name: string }[]
  email_verified_at: string | null
  last_login_at: string | null
  created_at: string
  updated_at: string
}

export type CreateApiUserInput = {
  email: string
  username: string
  first_name: string
  middle_name: string | null
  last_name: string
  phone: string | null
  role_id: string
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
  cid: string
  email: string
  phone: string
  dateOfBirth: string
  gender: string
  maritalStatus: string
  qualification: string
  country: string
  volunteerTerm: string
  organization: string
  dzongkhag: string
  gewog: string
  village: string
  role: string
  status: ManagedUserStatus
  apiStatus?: ApiManagedUserStatus
  activationSent: string
  lastLogin: string
}

export type ManagedUserInput = Omit<ManagedUser, "id" | "status" | "activationSent" | "lastLogin">
