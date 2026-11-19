import { emptyOrganizationDetails } from "@/features/organizations/types/details"
import type {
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
  organizationAffiliationConfirmed: false,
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
  ...emptyOrganizationDetails,
  reason: "",
}
