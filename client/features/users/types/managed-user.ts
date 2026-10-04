export type ManagedUserStatus = "ACTIVE" | "INACTIVE" | "PENDING"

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
  activationSent: string
  lastLogin: string
}

export type ManagedUserInput = Omit<ManagedUser, "id" | "status" | "activationSent" | "lastLogin">
