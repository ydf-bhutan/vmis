export type ManagedUserStatus = "ACTIVE" | "INACTIVE" | "PENDING"

export type ApiManagedUserStatus =
  "PENDING" | "ACTIVE" | "SUSPENDED" | "DEACTIVATED"

export type ApiManagedUser = {
  id: string
  email: string
  status: ApiManagedUserStatus
  full_name: string
  cid: string | null
  date_of_birth: string | null
  gender: string | null
  marital_status: string | null
  phone: string | null
  qualification: string | null
  country: string | null
  volunteer_term: string | null
  organization: string | null
  dzongkhag: string | null
  gewog: string | null
  chiwog: string | null
  motivation?: string | null
  roles: { id: string; code: string; name: string }[]
  permissions?: string[]
  email_verified_at: string | null
  last_login_at: string | null
  created_at: string
  updated_at: string
}

export type CreateApiUserInput = {
  email: string
  full_name: string
  cid: string | null
  date_of_birth: string
  gender: string
  marital_status: string
  phone: string | null
  qualification: string | null
  country: string
  volunteer_term: string
  organization: string | null
  dzongkhag: string
  gewog: string
  chiwog: string
  role_id: string
}

export type UpdateApiUserInput = Omit<CreateApiUserInput, "role_id"> & { role_id?: string | null }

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
  chiwog: string
  role: string
  reasonForJoining: string
  status: ManagedUserStatus
  apiStatus?: ApiManagedUserStatus
  roleCodes?: string[]
  permissions?: string[]
  activationSent: string
  lastLogin: string
}

export type ManagedUserInput = Omit<
  ManagedUser,
  "id" | "status" | "activationSent" | "lastLogin" | "roleCodes"
>
