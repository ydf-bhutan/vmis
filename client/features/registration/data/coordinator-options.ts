import { emptyOrganizationDetails } from "@/features/organizations/types/details"
import type {
  ApplicationStep,
  CoordinatorDraft,
  CoordinatorKind,
} from "@/features/registration/types/coordinator-application"

export const coordinatorPages = {
  cluster: {
    eyebrow: "Cluster coordinator application",
    title: "Guide young people.",
    accent: "Grow a community of service.",
    description:
      "Apply to support volunteers in your school or organization / institution. Bring your experience, encouragement and commitment to Y-VIA.",
    label: "Cluster Coordinator",
  },
  dzongkhag: {
    eyebrow: "Dzongkhag coordinator application",
    title: "Connect local effort.",
    accent: "Support shared progress.",
    description:
      "Help local coordinators work together and support youth participation across your Dzongkhag.",
    label: "Dzongkhag Coordinator",
  },
} satisfies Record<
  CoordinatorKind,
  {
    eyebrow: string
    title: string
    accent: string
    description: string
    label: string
  }
>

export function applicationSteps(kind: CoordinatorKind): {
  id: ApplicationStep
  label: string
  title: string
  description: string
}[] {
  return [
    {
      id: "details",
      label: "Your details",
      title: "Introduce yourself.",
      description:
        "Add your professional and contact details so YDF can get to know you.",
    },
    {
      id: "scope",
      label: kind === "cluster" ? "Organization / Institution" : "Dzongkhag",
      title:
        kind === "cluster"
          ? "Connect with your organization / institution."
          : "Where would you like to serve?",
      description:
        kind === "cluster"
          ? "Find your organization / institution or request to add it without leaving your application."
          : "Select the existing Dzongkhag you are applying to coordinate.",
    },
    {
      id: "application",
      label: "Application",
      title: "Tell us about your application.",
      description:
        "Share your motivation, relevant experience and any supporting documents.",
    },
  ]
}

export const initialCoordinatorDraft: CoordinatorDraft = {
  firstName: "",
  middleName: "",
  lastName: "",
  username: "",
  email: "",
  password: "",
  confirmPassword: "",
  gender: "",
  dateOfBirth: "",
  phone: "",
  phoneCountry: "BT",
  maritalStatus: "",
  qualification: "",
  designation: "",
  dzongkhag: "",
  country: "",
  countryCode: "",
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
  reason: "",
  experience: "",
}
