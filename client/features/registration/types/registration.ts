export type PersonalDraft = {
  firstName: string
  lastName: string
  gender: string
  dateOfBirth: string
  phone: string
  maritalStatus: string
  qualification: string
  username: string
  email: string
  password: string
  confirmPassword: string
}
export type OrganizationDraft = {
  dzongkhag: string
  organizationId: string
  organizationName: string
  organizationType: string
  organizationAddress: string
  organizationEmail: string
  organizationPhone: string
  referenceNumber: string
}
export type RegistrationDraft = PersonalDraft &
  OrganizationDraft & {
    country: string
    address: string
    volunteerTerm: string
    motivation: string
    guardianName: string
    guardianRelationship: string
    guardianPhone: string
    guardianEmail: string
  }
export type RegistrationErrors = Partial<
  Record<keyof RegistrationDraft | "consent", string>
>
