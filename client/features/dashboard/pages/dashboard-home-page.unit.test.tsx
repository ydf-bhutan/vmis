import { fireEvent, render, screen } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { OnboardingStatus } from "@/features/registration/types/api"
import { DashboardHomePage } from "./dashboard-home-page"

const state = vi.hoisted(() => ({
  permissions: [] as string[],
  roles: [] as string[],
  assignments: [] as { id: string; name: string }[],
  accessPending: false,
  accessError: false,
  accessRefetch: vi.fn(),
  onboardingPending: false,
  onboardingError: false,
  onboardingRefetch: vi.fn(),
  onboarding: undefined as OnboardingStatus | undefined,
  membershipReview: true,
  eventSummary: vi.fn(),
  applications: vi.fn(),
  organizations: vi.fn(),
  consents: vi.fn(),
}))

vi.mock("@tanstack/react-query", () => ({
  useQuery: ({ queryKey }: { queryKey: unknown[] }) => ({
    isEnabled: false,
    isSuccess: queryKey.includes("dashboard-assignment"),
    data: queryKey.includes("dashboard-assignment")
      ? { assignments: state.assignments, more: false }
      : undefined,
  }),
}))
vi.mock("@/features/events/hooks/use-events", () => ({
  useEventSummary: state.eventSummary,
  useEvents: () => ({ data: { data: [] } }),
  useMyEventParticipation: (period: string) => ({
    data: {
      data: [
        {
          event_id: period === "UPCOMING" ? "event-1" : "event-2",
          event_title:
            period === "UPCOMING" ? "Community cleanup" : "Youth forum",
          event_start_at: null,
          timezone_name: "Asia/Thimphu",
          venue_name: "<div><b>Location</b></div><ul><li>Thimphu</li></ul>",
        },
      ],
    },
  }),
  useVolunteerOpportunities: () => ({
    data: {
      pages: [
        {
          data: [
            {
              id: "event-3",
              title: "Tree planting",
              status: "OPEN",
              audience_matches: true,
              venue_name:
                "<div><b>Meeting point</b></div><ul><li>Clock Tower</li></ul>",
            },
            {
              id: "event-4",
              title: "Restricted workshop",
              status: "OPEN",
              audience_matches: false,
            },
          ],
        },
      ],
    },
  }),
  useMyEventParticipationSummary: () => ({
    data: { data: { attendance_days_awaiting_confirmation: 2 } },
  }),
}))
vi.mock("@/features/coordinators/hooks/use-coordinators", () => ({
  useApplications: (filters: unknown, enabled = true) =>
    enabled ? state.applications(filters) : { isPending: true },
}))
vi.mock("@/features/volunteer-consents/hooks/use-volunteer-consents", () => ({
  useConsents: (mode: string, filters: unknown, enabled = true) =>
    enabled ? state.consents(mode, filters) : { isPending: true },
}))
vi.mock(
  "@/features/organization-requests/hooks/use-organization-requests",
  () => ({
    useOrganizationRequests: (filters: unknown, enabled = true) =>
      enabled ? state.organizations(filters) : { isPending: true },
  })
)
vi.mock("@/features/organization-memberships/hooks/use-memberships", () => ({
  useMemberships: () => ({ data: { meta: { total_items: 2 } } }),
}))

vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({
    data: {
      id: "current-account",
      permissions: state.permissions,
      role_codes: state.roles,
    },
    isPending: state.accessPending,
    isError: state.accessError,
    refetch: state.accessRefetch,
  }),
}))
vi.mock("@/features/registration/hooks/use-registration-options", () => ({
  useRegistrationOptions: () => ({
    data: {
      membership_requires_verification: state.membershipReview,
    },
  }),
}))
vi.mock("@/features/registration/hooks/use-my-onboarding", () => ({
  useMyApplicationDrafts: () => ({ data: [] }),
  useMyOnboarding: () => ({
    data: state.onboarding,
    isPending: state.onboardingPending,
    isError: state.onboardingError,
    refetch: state.onboardingRefetch,
  }),
}))

beforeEach(() => {
  vi.clearAllMocks()
  state.eventSummary.mockReturnValue({
    data: { open: 4, awaiting_approval: 3, attendance_to_review: 2 },
  })
  state.applications.mockReturnValue({ data: { meta: { total_items: 7 } } })
  state.organizations.mockReturnValue({ data: { meta: { total_items: 0 } } })
  state.consents.mockReturnValue({ data: { meta: { total_items: 8 } } })
  state.permissions = ["profile.read"]
  state.roles = []
  state.assignments = []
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
  it("renders the confirmed review rows and participation state after initial data arrives", () => {
    state.roles = ["ADMIN"]
    state.permissions = [
      "profile.read",
      "events.read",
      "coordinators.applications.read_all",
      "organizations.requests.read_all",
      "volunteers.consents.read_all",
    ]
    state.onboardingPending = true
    state.applications.mockReturnValue({ isPending: true })
    state.consents.mockReturnValue({ isPending: true })
    state.eventSummary.mockReturnValue({ isPending: true })
    const { rerender } = render(<DashboardHomePage />)
    expect(
      screen.getByRole("heading", { name: "Event operations" })
    ).toBeVisible()
    expect(
      screen.queryByRole("heading", { name: "Pending reviews" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("heading", { name: "My profile" })
    ).not.toBeInTheDocument()

    state.applications.mockReturnValue({ data: { meta: { total_items: 3 } } })
    rerender(<DashboardHomePage />)
    expect(
      screen.queryByRole("heading", { name: "Pending reviews" })
    ).not.toBeInTheDocument()

    state.consents.mockReturnValue({ data: { meta: { total_items: 0 } } })
    state.onboardingPending = false
    rerender(<DashboardHomePage />)
    expect(
      screen.getByRole("heading", { name: "Pending reviews" })
    ).toBeVisible()
    expect(screen.getByText("3 pending")).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "Consent Verification" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("link", {
        name: "Organization / Institution Requests",
      })
    ).not.toBeInTheDocument()
    expect(screen.getByRole("link", { name: "View my profile" })).toBeVisible()
  })

  it("welcomes a verified new volunteer and offers setup from the dashboard", () => {
    state.permissions = ["profile.read", "activities.read"]
    state.onboarding!.volunteer.volunteer_role = true
    state.onboarding!.volunteer.profile_complete = false
    state.onboarding!.volunteer.consent_required = false
    state.onboarding!.volunteer.blocking_reasons = [
      "PROFILE_INCOMPLETE",
      "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE",
    ]
    render(<DashboardHomePage />)
    expect(screen.getByText("Complete your profile")).toBeVisible()
    expect(screen.getByText("Personal details")).toBeVisible()
    expect(screen.queryByText("Guardian consent")).not.toBeInTheDocument()
    expect(
      screen.getByRole("link", { name: "Complete my profile" })
    ).toHaveAttribute("href", "/dashboard/profile")
    expect(screen.getByRole("link", { name: "Explore events" })).toBeVisible()
  })

  it("distinguishes pending reviews from work the user still needs to do", () => {
    state.permissions = ["profile.read", "activities.read"]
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
    expect(
      screen.getByText("Awaiting organization / institution approval")
    ).toBeVisible()
    expect(screen.getByText("Awaiting consent review")).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "Complete my profile" })
    ).not.toBeInTheDocument()
    expect(screen.getByRole("link", { name: "Explore events" })).toBeVisible()
  })

  it("gives an administrator management links and optional volunteering without setup warnings", () => {
    state.roles = ["ADMIN"]
    state.permissions = [
      "profile.read",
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

    expect(screen.getByRole("link", { name: "User Accounts" })).toHaveAttribute(
      "href",
      "/dashboard/users"
    )
    expect(
      screen.getByRole("link", { name: "Roles & Permissions" })
    ).toBeVisible()
    expect(screen.getByRole("link", { name: "Manage events" })).toBeVisible()
    expect(
      screen.getByRole("link", { name: "Coordinator Applications" })
    ).toBeVisible()
    expect(screen.getByText("7 pending")).toBeVisible()
    expect(screen.getByText("Open events")).toBeVisible()
    expect(screen.getByText("4")).toBeVisible()
    expect(
      screen.getByRole("link", { name: "Categories & Frameworks" })
    ).toBeVisible()
    expect(
      screen.getByRole("link", { name: "View my profile" })
    ).toHaveAttribute("href", "/dashboard/profile")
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
    expect(state.consents).toHaveBeenCalledWith("coordinator", {
      page: 1,
      page_size: 1,
      status: "PENDING",
    })
    expect(state.applications).not.toHaveBeenCalled()
    expect(state.eventSummary).not.toHaveBeenCalled()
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
      screen.queryByRole("link", { name: "Manage events" })
    ).not.toBeInTheDocument()
  })

  it("keeps membership history available when verification is disabled", () => {
    state.permissions = ["organizations.memberships.read_scoped"]
    state.membershipReview = false
    render(<DashboardHomePage />)
    expect(
      screen.getByRole("link", { name: "Membership Requests" })
    ).toBeVisible()
    expect(screen.getByText("Quick links")).toBeVisible()
  })

  it("keeps participation warnings and event discovery for an enrolled volunteer", () => {
    state.permissions = [
      "profile.read",
      "activities.read",
      "testimonials.read_own",
    ]
    state.onboarding!.volunteer.volunteer_role = true
    render(<DashboardHomePage />)
    expect(screen.getByText("Setup or review needed")).toBeVisible()
    expect(
      screen.getByText("Location and organization / institution")
    ).toBeVisible()
    expect(
      screen.getByRole("link", { name: "Complete my profile" })
    ).toBeVisible()
    expect(screen.getByRole("link", { name: "Explore events" })).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "View my applications" })
    ).not.toBeInTheDocument()
    expect(screen.queryByText("Quick links")).not.toBeInTheDocument()
  })

  it("still enforces participation requirements for an administrator who also volunteers", () => {
    state.permissions = ["profile.read", "users.read", "activities.read"]
    state.onboarding!.volunteer.volunteer_role = true
    render(<DashboardHomePage />)
    expect(screen.getByRole("link", { name: "User Accounts" })).toBeVisible()
    expect(screen.getByText("Setup or review needed")).toBeVisible()
    expect(screen.getByText("Guardian consent")).toBeVisible()
  })

  it("shows a ready volunteer's status without asking for setup", () => {
    state.permissions = ["profile.read", "activities.read"]
    state.onboarding!.volunteer.volunteer_role = true
    state.onboarding!.volunteer.eligible_for_participation = true
    state.onboarding!.volunteer.blocking_reasons = []
    render(<DashboardHomePage />)
    expect(screen.getByText("Participation ready")).toBeVisible()
    expect(
      screen.getByRole("button", { name: "Scan attendance QR" })
    ).toBeVisible()
    expect(screen.getByRole("link", { name: "Tree planting" })).toHaveAttribute(
      "href",
      "/dashboard/volunteer-events/event-3"
    )
    expect(screen.queryByText("Restricted workshop")).not.toBeInTheDocument()
    expect(screen.getByText("Meeting point").tagName).toBe("B")
    expect(screen.getByText("Clock Tower").tagName).toBe("LI")
    expect(screen.getByText("Thimphu").tagName).toBe("LI")
    expect(screen.getByRole("link", { name: "Youth forum" })).toBeVisible()
    expect(screen.queryByText("Guardian consent")).not.toBeInTheDocument()
    expect(
      screen.getByRole("link", { name: "Community cleanup" })
    ).toHaveAttribute("href", "/dashboard/volunteer-events/event-1")
    expect(
      screen.getByText("2 attendance days await confirmation.")
    ).toBeVisible()
    expect(
      screen.queryByRole("link", { name: "Complete my profile" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("link", { name: "View my profile" })
    ).not.toBeInTheDocument()
  })

  it("keeps the home focused on participation for accounts without management grants", () => {
    render(<DashboardHomePage />)
    expect(
      screen.queryByRole("link", { name: "View my applications" })
    ).not.toBeInTheDocument()
    expect(screen.getByRole("link", { name: "View my profile" })).toBeVisible()
    expect(screen.queryByText("Quick links")).not.toBeInTheDocument()
    // Nobody can register this account for events yet, so no check-in.
    expect(
      screen.queryByRole("button", { name: "Scan attendance QR" })
    ).not.toBeInTheDocument()
  })

  it("highlights a personal coordinator application that requires changes", () => {
    state.permissions = ["profile.read", "users.read"]
    state.onboarding!.coordinator_applications = [
      { id: "application-1", status: "REVISION_REQUIRED" } as NonNullable<
        OnboardingStatus["coordinator_applications"]
      >[number],
    ]
    render(<DashboardHomePage />)
    expect(screen.getByRole("link", { name: "User Accounts" })).toBeVisible()
    expect(
      screen.getByRole("link", { name: "Update application" })
    ).toHaveAttribute(
      "href",
      "/dashboard/my-coordinator-applications/application-1"
    )
  })

  it("shows the pending PSEA state without mounting event management", () => {
    state.onboarding!.coordinator_applications = [
      {
        id: "application-1",
        status: "APPROVED",
        psea_status: "PENDING",
      } as NonNullable<OnboardingStatus["coordinator_applications"]>[number],
    ]
    render(<DashboardHomePage />)
    expect(screen.getByText("Certificate awaiting review")).toBeVisible()
    expect(
      screen.getByRole("link", { name: "View application" })
    ).toHaveAttribute(
      "href",
      "/dashboard/my-coordinator-applications/application-1"
    )
    expect(state.eventSummary).not.toHaveBeenCalled()
    expect(
      screen.queryByRole("link", { name: "Submit PSEA certificate" })
    ).toBeNull()
  })

  it.each([
    [
      "CLUSTER_COORDINATOR",
      "Assigned Organizations / Institutions",
      "Community School",
      "/dashboard/reports",
    ],
    [
      "DZONGKHAG_COORDINATOR",
      "Assigned Dzongkhags",
      "Thimphu",
      "/dashboard/reports",
    ],
  ])("prioritizes assigned work for %s", (role, heading, name, reportHref) => {
    state.roles = [role]
    state.permissions = ["profile.read", "events.read", "reports.read"]
    state.assignments = [{ id: "assignment", name }]
    render(<DashboardHomePage />)
    expect(screen.getAllByRole("heading", { level: 2 })[0]).toHaveTextContent(
      heading
    )
    expect(screen.getByText(name)).toBeVisible()
    expect(
      screen
        .getAllByRole("link")
        .some((link) => link.getAttribute("href") === reportHref)
    ).toBe(true)
    expect(screen.queryByText("Your upcoming events")).toBeNull()
  })

  it("keeps scoped event requests idle when a coordinator has no live assignment", () => {
    state.roles = ["DZONGKHAG_COORDINATOR"]
    state.permissions = ["profile.read", "events.read"]
    render(<DashboardHomePage />)
    expect(screen.getByText("You have no current assignments.")).toBeVisible()
    expect(state.eventSummary).not.toHaveBeenCalled()
  })

  it("keeps management available when participation data fails, with a working retry", () => {
    state.permissions = ["profile.read", "users.read"]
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
    state.permissions = ["profile.read", "users.read"]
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
