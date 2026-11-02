import { emptyOrganizationDetails } from "@/features/organizations/types/details"
import type { RegistrationDraft } from "@/features/registration/types/registration"

export const steps = [
  {
    label: "Your details",
    title: "Tell us about yourself.",
    description:
      "Add your personal and contact details to help us get to know you.",
  },
  {
    label: "Your organization / institution",
    title: "Connect with your local network.",
    description:
      "Tell us where you are based and the organization / institution you belong to.",
  },
  {
    label: "Participation",
    title: "Tell us what brings you to Y-VIA.",
    description:
      "Share why you would like to volunteer and add your consent document.",
  },
  {
    label: "Your account",
    title: "Set up your account.",
    description:
      "Add your email address and create a password to access your VMIS account.",
  },
] as const

export const genders = ["Male", "Female", "Other", "Prefer not to say"]
export const maritalStatuses = [
  "Single",
  "Married",
  "Other",
  "Prefer not to say",
]

export const initialDraft: RegistrationDraft = {
  firstName: "",
  middleName: "",
  lastName: "",
  username: "",
  gender: "",
  dateOfBirth: "",
  phone: "",
  phoneCountry: "BT",
  maritalStatus: "",
  qualification: "",
  country: "",
  countryCode: "",
  dzongkhag: "",
  gewog: "",
  chiwog: "",
  organizationId: "",
  organizationName: "",
  organizationType: "",
  organizationLogoFileId: "",
  organizationEmail: "",
  organizationPhone: "",
  organizationPhoneCountry: "BT",
  referenceNumber: "",
  ...emptyOrganizationDetails,
  guardianName: "",
  guardianRelationship: "",
  guardianPhone: "",
  guardianPhoneCountry: "BT",
  guardianEmail: "",
  address: "",
  volunteerTerm: "",
  motivation: "",
  email: "",
  password: "",
  confirmPassword: "",
}
