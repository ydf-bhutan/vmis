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
      "Apply to support volunteers in your school, institution or organization. Bring your experience, encouragement and commitment to Y-VIA.",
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
      id: "account",
      label: "Your account",
      title: "Start with one VMIS account.",
      description:
        "Create an account and verify your email to open your dashboard. Signed-in users can continue with their saved profile.",
    },
    {
      id: "verification",
      label: "Verify email",
      title: "Confirm your email address.",
      description:
        "Confirm the email address for your account before submitting.",
    },
    {
      id: "details",
      label: "Your details",
      title: "Introduce yourself.",
      description:
        "Add your professional and contact details so YDF can get to know you.",
    },
    {
      id: "scope",
      label: kind === "cluster" ? "Organization" : "Dzongkhag",
      title:
        kind === "cluster"
          ? "Connect with your organization."
          : "Where would you like to serve?",
      description:
        kind === "cluster"
          ? "Find your organization or request to add it without leaving your application."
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
  organizationAddress: "",
  organizationEmail: "",
  organizationPhone: "",
  organizationPhoneCountry: "BT",
  referenceNumber: "",
  reason: "",
  experience: "",
}
