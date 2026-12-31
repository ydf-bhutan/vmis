import { render, screen } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  ParticipationNotice,
  ParticipationRequirementsDialog,
} from "./participation-notice"
import type { OnboardingStatus } from "../types/api"

type Volunteer = OnboardingStatus["volunteer"]

const state = vi.hoisted(() => ({
  volunteer: {} as unknown,
  roles: [] as string[],
}))
vi.mock("../hooks/use-my-onboarding", () => ({
  useMyOnboarding: () => ({ data: { volunteer: state.volunteer } }),
}))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "me", role_codes: state.roles } }),
}))

function account(roles: string[], volunteer: Partial<Volunteer>) {
  state.roles = roles
  state.volunteer = {
    volunteer_role: false,
    participation_basis: null,
    application_status: null,
    consent_status: null,
    organization_membership_status: null,
    eligible_for_participation: false,
    blocking_reasons: [],
    ...volunteer,
  }
}
const NO_BASIS = "VOLUNTEER_ROLE_NOT_ASSIGNED"
const CONSENT = "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED"
const MEMBERSHIP = "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE"
const staff = { participation_basis: "STAFF" as const }
const enrolled = {
  volunteer_role: true,
  participation_basis: "VOLUNTEER" as const,
}

beforeEach(() => account([], {}))

describe("participation notice", () => {
  it.each<[string, string[], Partial<Volunteer>, RegExp, string, string]>([
    [
      "an administrator with missing details",
      ["ADMIN"],
      { ...staff, blocking_reasons: ["PROFILE_INCOMPLETE", CONSENT] },
      /Complete your personal details/,
      "Complete personal details",
      "/dashboard/profile/edit",
    ],
    [
      "staff who need guardian consent",
      ["EVENT_OFFICER"],
      { ...staff, blocking_reasons: [CONSENT] },
      /Submit or update your guardian consent/,
      "Manage guardian consent",
      "/dashboard/profile/participation",
    ],
    [
      "a basic account",
      ["USER"],
      { blocking_reasons: [NO_BASIS, "PROFILE_INCOMPLETE"] },
      /Apply as a volunteer to register/,
      "Apply as a volunteer",
      "/dashboard/profile/complete?flow=volunteer",
    ],
    [
      "a pending applicant",
      ["USER"],
      { application_status: "PENDING", blocking_reasons: [NO_BASIS] },
      /awaiting review/,
      "View application status",
      "/dashboard/profile",
    ],
    [
      "a rejected applicant",
      ["USER"],
      { application_status: "REJECTED", blocking_reasons: [NO_BASIS] },
      /was rejected/,
      "Review my profile",
      "/dashboard/profile",
    ],
    [
      "a volunteer without a membership",
      ["VOLUNTEER"],
      { ...enrolled, blocking_reasons: [MEMBERSHIP] },
      /approved Organization \/ Institution membership/,
      "Review my membership",
      "/dashboard/my-organizations",
    ],
    [
      "a volunteer whose consent still needs work while membership is reviewed",
      ["VOLUNTEER"],
      {
        ...enrolled,
        organization_membership_status: "PENDING",
        blocking_reasons: [MEMBERSHIP, CONSENT],
      },
      /Submit or update your guardian consent/,
      "Manage guardian consent",
      "/dashboard/profile/participation",
    ],
  ])("tells %s what to do next", (_, roles, volunteer, text, label, href) => {
    account(roles, volunteer)
    render(<ParticipationNotice />)
    expect(screen.getByText(text)).toBeVisible()
    expect(screen.getByRole("button", { name: label })).toHaveAttribute(
      "href",
      href
    )
  })

  it.each(["ADMIN", "EVENT_OFFICER"])(
    "does not send %s to an application the server refuses",
    (role) => {
      account([role], { blocking_reasons: [NO_BASIS] })
      const { unmount } = render(<ParticipationNotice />)
      expect(screen.getByText(/Ask an administrator/)).toBeVisible()
      expect(screen.queryByRole("button")).not.toBeInTheDocument()
      unmount()

      render(<ParticipationRequirementsDialog open onOpenChange={vi.fn()} />)
      expect(
        screen.getByText("Have a role that includes taking part in events")
      ).toBeVisible()
      expect(screen.queryByText(/Apply as a volunteer/)).not.toBeInTheDocument()
    }
  )

  it("stays hidden for anyone who can already register", () => {
    account(["ADMIN"], { ...staff, eligible_for_participation: true })
    const { container } = render(<ParticipationNotice />)
    expect(container).toBeEmptyDOMElement()
  })
})
