import type { RegistrationDraft } from "@/features/registration/types/registration"

export const steps = [
  {
    label: "Your details",
    title: "Tell us about yourself.",
    description:
      "Add your personal and contact details to help us get to know you.",
  },
  {
    label: "Your organization",
    title: "Connect with your local network.",
    description:
      "Tell us where you are based and the school, institution or organization you belong to.",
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
export const qualifications = [
  "Primary education",
  "Lower secondary education",
  "Middle secondary education",
  "Higher secondary education",
  "Certificate or diploma",
  "Bachelor's degree",
  "Postgraduate degree",
  "Other",
]
export const volunteerTerms = [
  "Up to 6 months",
  "6–12 months",
  "More than 1 year",
]

export const initialDraft: RegistrationDraft = {
  firstName: "",
  lastName: "",
  username: "",
  gender: "",
  dateOfBirth: "",
  phone: "",
  maritalStatus: "",
  qualification: "",
  country: "Bhutan",
  dzongkhag: "",
  organizationId: "",
  organizationName: "",
  organizationType: "",
  organizationAddress: "",
  organizationEmail: "",
  organizationPhone: "",
  referenceNumber: "",
  guardianName: "",
  guardianRelationship: "",
  guardianPhone: "",
  guardianEmail: "",
  address: "",
  volunteerTerm: "",
  motivation: "",
  email: "",
  password: "",
  confirmPassword: "",
}
