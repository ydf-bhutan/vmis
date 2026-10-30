import { fireEvent, render, screen, within } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { OnboardingStatus } from "@/features/registration/types/api"
import { DashboardHomePage } from "./dashboard-home-page"

const state = vi.hoisted(() => ({
  permissions: [] as string[],
  accessPending: false,
  accessError: false,
  accessRefetch: vi.fn(),
  onboardingPending: false,
  onboardingError: false,
  onboardingRefetch: vi.fn(),
  onboarding: undefined as OnboardingStatus | undefined,
  membershipReview: true,
}))

vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({
    data: { id: "current-account", permissions: state.permissions },
    isPending: state.accessPending,
    isError: state.accessError,
    refetch: state.accessRefetch,
  }),
}))
vi.mock("@/features/registration/hooks/use-registration-directory", () => ({
  useRegistrationDirectory: () => ({
    data: {
      policies: { membership_requires_verification: state.membershipReview },
    },
  }),
}))
vi.mock("@/features/registration/hooks/use-my-onboarding", () => ({
  useMyOnboarding: () => ({
    data: state.onboarding,
    isPending: state.onboardingPending,
    isError: state.onboardingError,
    refetch: state.onboardingRefetch,
  }),
}))

beforeEach(() => {
  state.permissions = []
  state.accessPending = false
  state.accessError = false
  state.onboardingPending = false
  state.onboardingError = false
  state.membershipReview = true
  state.onboarding = {
    account: { created: true, email_verified: true },
    volunteer: {
      volunteer_role: false,
      eligible_for_participation: false,
      organization_membership_status: null,
      consent_status: null,
      blocking_reasons: [
        "VOLUNTEER_ROLE_NOT_ASSIGNED",
        "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE",
        "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED",
      ],
    },
    coordinator_applications: [],
  }
})

describe("dashboard home", () => {
  it("welcomes a verified new volunteer and offers setup from the dashboard", () => {
    state.permissions = ["activities.read"]
    state.onboarding!.volunteer.volunteer_role = true
    state.onboarding!.volunteer.profile_complete = false
    state.onboarding!.volunteer.consent_required = false
    state.onboarding!.volunteer.blocking_reasons = [
      "PROFILE_INCOMPLETE",
      "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE",
    ]
    render(<DashboardHomePage />)
    expect(screen.getByText("Your account is ready")).toBeVisible()
    expect(screen.getByText("Personal details")).toBeVisible()
    expect(screen.queryByText("Guardian consent")).not.toBeInTheDocument()
    expect(
      screen.getByRole("link", { name: "Complete participation details" })
    ).toHaveAttribute("href", "/dashboard/participation-setup")
    expect(screen.getByRole("link", { name: "Explore events" })).toBeVisible()
  })

  it("distinguishes pending reviews from work the user still needs to do", () => {
    state.permissions = ["activities.read"]
    Object.assign(state.onboarding!.volunteer, {
      volunteer_role: true,
      profile_complete: true,
      consent_required: true,
      organization_membership_status: "PENDING",
      consent_status: "PENDING",
      blocking_reasons: [
        "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE",
        "PARENT_GUARDIAN_CONSENT_NOT_VERIFIED",
      ],
    })
    render(<DashboardHomePage />)
    expect(screen.getByText("Awaiting review")).toBeVisible()
    expect(screen.getByText("Awaiting organization approval")).toBeVisible()
    expect(screen.getByText("Awaiting consent review")).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "Complete participation details" })
    ).not.toBeInTheDocument()
    expect(screen.getByRole("link", { name: "Explore events" })).toBeVisible()
  })

  it("gives an administrator management links and optional volunteering without setup warnings", () => {
    state.permissions = [
      "users.read",
      "roles.read",
      "events.read",
      "coordinators.applications.read_all",
      "skills.read",
      "activities.read",
      "announcements.read",
      "resources.read",
      "testimonials.read_all",
    ]
    render(<DashboardHomePage />)

    const management = within(
      screen.getByRole("region", { name: "Your management workspace" })
    )
    expect(
      management.getByRole("link", { name: "User Accounts" })
    ).toHaveAttribute("href", "/dashboard/users")
    expect(
      management.getByRole("link", { name: "Roles & Permissions" })
    ).toBeVisible()
    expect(
      management.getByRole("link", { name: "Manage Events" })
    ).toBeVisible()
    expect(
      management.getByRole("link", { name: "Coordinator Applications" })
    ).toBeVisible()
    expect(
      management.getByRole("link", { name: "Categories & Frameworks" })
    ).toHaveAttribute("href", "/dashboard/catalogs")
    expect(
      management.getByRole("link", { name: "Announcements" })
    ).toBeVisible()
    expect(
      management.queryByRole("link", { name: "Discover Events" })
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole("link", { name: "Set up volunteering" })
    ).toHaveAttribute("href", "/dashboard/participation-setup")
    expect(screen.queryByText("Setup or review needed")).not.toBeInTheDocument()
    expect(
      screen.queryByText(/affiliation needs approval/)
    ).not.toBeInTheDocument()
    expect(screen.queryByText(/required consent needs/)).not.toBeInTheDocument()
    expect(
      screen.queryByRole("heading", { name: "My coordinator applications" })
    ).not.toBeInTheDocument()
  })

  it("uses scoped grants for a custom manager without exposing administration", () => {
    state.permissions = [
      "volunteers.read_scoped",
      "volunteers.consents.read_scoped",
      "organizations.memberships.read_scoped",
    ]
    render(<DashboardHomePage />)
    expect(screen.getByRole("link", { name: "Volunteers" })).toBeVisible()
    expect(
      screen.getByRole("link", { name: "Consent Verification" })
    ).toBeVisible()
    expect(
      screen.getByRole("link", { name: "Membership Requests" })
    ).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "User Accounts" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("link", { name: "Manage Events" })
    ).not.toBeInTheDocument()
  })

  it("respects membership-review policy on management shortcuts", () => {
    state.permissions = ["organizations.memberships.read_scoped"]
    state.membershipReview = false
    render(<DashboardHomePage />)
    expect(
      screen.queryByRole("link", { name: "Membership Requests" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByText("Your management workspace")
    ).not.toBeInTheDocument()
  })

  it("keeps participation warnings and event discovery for an enrolled volunteer", () => {
    state.permissions = ["activities.read", "testimonials.read_own"]
    state.onboarding!.volunteer.volunteer_role = true
    render(<DashboardHomePage />)
    expect(screen.getByText("Setup or review needed")).toBeVisible()
    expect(screen.getByText("Location and organization")).toBeVisible()
    expect(
      screen.getByRole("link", { name: "Complete participation details" })
    ).toBeVisible()
    expect(screen.getByRole("link", { name: "Explore events" })).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "View my applications" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByText("Your management workspace")
    ).not.toBeInTheDocument()
  })

  it("still enforces participation requirements for an administrator who also volunteers", () => {
    state.permissions = ["users.read", "activities.read"]
    state.onboarding!.volunteer.volunteer_role = true
    render(<DashboardHomePage />)
    expect(screen.getByRole("link", { name: "User Accounts" })).toBeVisible()
    expect(screen.getByText("Setup or review needed")).toBeVisible()
    expect(screen.getByText("Guardian consent")).toBeVisible()
  })

  it("shows a ready volunteer's status without asking for setup", () => {
    state.permissions = ["activities.read"]
    state.onboarding!.volunteer.volunteer_role = true
    state.onboarding!.volunteer.eligible_for_participation = true
    state.onboarding!.volunteer.blocking_reasons = []
    render(<DashboardHomePage />)
    expect(screen.getByText("Participation ready")).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "Complete participation details" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("link", { name: "Set up volunteering" })
    ).not.toBeInTheDocument()
  })

  it("keeps the home focused on participation for accounts without management grants", () => {
    render(<DashboardHomePage />)
    expect(
      screen.queryByRole("link", { name: "View my applications" })
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole("link", { name: "Set up volunteering" })
    ).toBeVisible()
    expect(
      screen.queryByText("Your management workspace")
    ).not.toBeInTheDocument()
  })

  it("keeps personal applications off the home even when a manager has applications", () => {
    state.permissions = ["users.read"]
    state.onboarding!.coordinator_applications = [
      { id: "application-1" } as NonNullable<
        OnboardingStatus["coordinator_applications"]
      >[number],
    ]
    render(<DashboardHomePage />)
    expect(screen.getByRole("link", { name: "User Accounts" })).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "View my applications" })
    ).not.toBeInTheDocument()
  })

  it("keeps management available when participation data fails, with a working retry", () => {
    state.permissions = ["users.read"]
    state.onboarding = undefined
    state.onboardingError = true
    render(<DashboardHomePage />)
    expect(screen.getByRole("link", { name: "User Accounts" })).toBeVisible()
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Could not load your participation requirements"
    )
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(state.onboardingRefetch).toHaveBeenCalledOnce()
    expect(screen.queryByText("Setup or review needed")).not.toBeInTheDocument()
  })

  it("does not flash participation setup while account permissions load", () => {
    state.accessPending = true
    render(<DashboardHomePage />)
    expect(
      screen.getByRole("status", { name: "Loading dashboard" })
    ).toBeVisible()
    expect(screen.queryByRole("link")).not.toBeInTheDocument()
  })

  it("hides cached management grants when access revalidation fails and offers retry", () => {
    state.permissions = ["users.read"]
    state.accessError = true
    render(<DashboardHomePage />)
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Could not load your workspace access"
    )
    expect(screen.queryByRole("link")).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(state.accessRefetch).toHaveBeenCalledOnce()
  })
})
