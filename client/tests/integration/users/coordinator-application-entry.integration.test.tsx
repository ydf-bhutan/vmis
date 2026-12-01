import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { renderWithProviders } from "@/tests/render"
import { MyCoordinatorApplicationsPage } from "@/features/registration/pages/my-coordinator-applications-page"
import { MyCoordinatorApplicationDetailsPage } from "@/features/registration/pages/my-coordinator-application-details-page"
import { CoordinatorApplicationForm } from "@/features/registration/components/coordinator-application-form"

const state = vi.hoisted(() => ({
  profile: {
    first_name: "Pema",
    date_of_birth: "2000-01-01",
    gender: "FEMALE",
    phone: "12345678",
  },
  request: vi.fn(),
  read: vi.fn(),
  push: vi.fn(),
  upload: vi.fn(),
  restore: vi.fn(),
  applications: [] as Array<Record<string, unknown>>,
  drafts: [] as Array<Record<string, unknown>>,
}))
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: state.push }) }))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "person" } }),
}))
vi.mock("@/features/permissions/hooks/use-permissions", () => ({
  usePermissions: () => ({ can: () => true }),
}))
vi.mock("@/features/portfolios/hooks", () => ({
  usePortfolio: () => ({
    data: { profile: state.profile, eligibility: { email_verified: true } },
    isError: false,
    refetch: vi.fn(),
  }),
}))
vi.mock("@/features/registration/hooks/use-registration-directory", () => ({
  useRegistrationDirectory: () => ({
    data: {
      policies: { coordinator_email_verification_required: true },
      districts: [],
      countries: [],
      qualifications: [],
      organizationTypes: [],
    },
    isPending: false,
    isError: false,
    refetch: vi.fn(),
  }),
}))
vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiRequest: state.read,
}))
vi.mock(
  "@/features/registration/hooks/use-my-onboarding",
  async (original) => ({
    ...(await original<
      typeof import("@/features/registration/hooks/use-my-onboarding")
    >()),
    useMyApplications: (
      _page: number,
      filters: { status?: string; applicationType?: string }
    ) => ({
      isSuccess: true,
      data: {
        data: state.applications.filter(
          (row) =>
            (!filters.status || row.status === filters.status) &&
            (!filters.applicationType ||
              row.application_type === filters.applicationType)
        ),
        meta: {
          total_items: state.applications.filter(
            (row) =>
              (!filters.status || row.status === filters.status) &&
              (!filters.applicationType ||
                row.application_type === filters.applicationType)
          ).length,
          total_pages: 1,
        },
      },
    }),
    useMyApplicationDrafts: () => ({ isSuccess: true, data: state.drafts }),
  })
)
vi.mock("@/features/registration/hooks/use-registration-account", () => ({
  useRegistrationAccount: () => ({
    restore: state.restore,
    account: { id: "person", verified: true },
  }),
}))
vi.mock("@/features/registration/api/registration-api", async (original) => ({
  ...(await original<
    typeof import("@/features/registration/api/registration-api")
  >()),
  registrationRequest: state.request,
  uploadDocument: state.upload,
}))
vi.mock("@/features/management/api/management-api", async (original) => ({
  ...(await original<
    typeof import("@/features/management/api/management-api")
  >()),
  getDocumentUrl: vi.fn(async () => ({
    download_url: "https://storage.vmis.test/document.pdf",
  })),
}))

describe("Coordinator application entry", () => {
  beforeEach(() => {
    state.profile = {
      first_name: "Pema",
      date_of_birth: "2000-01-01",
      gender: "FEMALE",
      phone: "12345678",
    }
    state.request.mockReset()
    state.push.mockReset()
    state.read.mockReset()
    state.read.mockImplementation(async (path: string) => ({
      data: state.applications.find((row) => row.id === path.split("/").at(-1)),
    }))
    state.upload.mockReset()
    state.applications = []
    state.drafts = []
    state.restore.mockImplementation(async () => ({
      profile: state.profile,
      account: { id: "person", email: "pema@example.test", verified: true },
      details: {
        account: { email: "pema@example.test", username: "pema" },
        location_path: [],
        profile: state.profile,
      },
    }))
  })
  it("offers one apply action and lets the applicant select a role", async () => {
    renderWithProviders(<MyCoordinatorApplicationsPage />)
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Apply as a coordinator" }))
    expect(
      screen.getByRole("link", { name: /Cluster Coordinator/ })
    ).toHaveAttribute("href", "/dashboard/my-coordinator-applications/cluster")
    expect(
      screen.getByRole("link", { name: /Dzongkhag Coordinator/ })
    ).toHaveAttribute(
      "href",
      "/dashboard/my-coordinator-applications/dzongkhag"
    )
  })
  it("keeps the selected role when personal details are missing", async () => {
    state.profile.phone = ""
    renderWithProviders(<MyCoordinatorApplicationsPage />)
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Apply as a coordinator" }))
    expect(
      screen.getByRole("link", { name: /Cluster Coordinator/ })
    ).toHaveAttribute("href", "/dashboard/profile/edit?application=cluster")
    expect(
      screen.getByRole("link", { name: /Dzongkhag Coordinator/ })
    ).toHaveAttribute("href", "/dashboard/profile/edit?application=dzongkhag")
  })
  it("blocks direct editor access before creating a draft", async () => {
    state.profile.phone = ""
    renderWithProviders(<CoordinatorApplicationForm kind="cluster" />)
    expect(await screen.findByText(/Add your phone number/)).toBeVisible()
    await waitFor(() => expect(state.request).not.toHaveBeenCalled())
    expect(
      screen.queryByRole("button", { name: /Save and continue/ })
    ).not.toBeInTheDocument()
  })
  it("distinguishes application approval from pending certificate review", () => {
    state.applications = [
      {
        id: "awaiting-psea-review",
        application_type: "ADMINISTRATIVE_AREA",
        status: "APPROVED",
        has_psea_certificate: true,
        psea_status: "PENDING",
      },
    ]
    renderWithProviders(<MyCoordinatorApplicationsPage />)
    const table = screen.getByRole("table")
    expect(table).toHaveTextContent("Application approved")
    expect(table).toHaveTextContent("PSEA awaiting review")
    expect(table).not.toHaveTextContent("PSEA approved")
  })

  it("shows submitted application details and actions", async () => {
    state.applications = [
      {
        id: "app-1",
        application_type: "ADMINISTRATIVE_AREA",
        administrative_area_id: "area",
        designation: "Teacher",
        reason: "I want to help",
        status: "PENDING",
        submitted_at: "2026-11-19T00:00:00Z",
        supporting_file_id: null,
        psea_certificate_file_id: null,
      },
    ]
    renderWithProviders(
      <MyCoordinatorApplicationDetailsPage applicationId="app-1" />
    )
    expect(
      screen.getByRole("heading", { name: "Coordinator application" })
    ).toBeVisible()
    expect(await screen.findByText("I want to help")).toBeVisible()
    expect(screen.getByText("Teacher")).toBeVisible()
    expect(
      screen.getByRole("button", { name: "Cancel application" })
    ).toBeVisible()
  })
  it("shows saved drafts and submitted applications together", () => {
    state.drafts = [
      { id: "draft-1", kind: "cluster", updated_at: "2026-11-19T00:00:00Z" },
    ]
    state.applications = [
      {
        id: "app-1",
        application_type: "ADMINISTRATIVE_AREA",
        status: "PENDING",
        submitted_at: "2026-11-19T00:00:00Z",
      },
    ]
    renderWithProviders(<MyCoordinatorApplicationsPage />)
    const table = screen.getByRole("table")
    expect(table).toHaveTextContent("Cluster Coordinator")
    expect(table).toHaveTextContent("Dzongkhag Coordinator")
    expect(table).toHaveTextContent("Draft")
    expect(table).toHaveTextContent("Pending")
  })
  it("filters drafts and submitted applications by status and type", async () => {
    state.drafts = [
      { id: "draft-1", kind: "cluster", updated_at: "2026-11-19T00:00:00Z" },
    ]
    state.applications = [
      {
        id: "app-1",
        application_type: "ADMINISTRATIVE_AREA",
        status: "PENDING",
        submitted_at: "2026-11-19T00:00:00Z",
      },
    ]
    renderWithProviders(<MyCoordinatorApplicationsPage />)
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Status" }))
    await user.click(
      await screen.findByRole("menuitemradio", { name: "Draft" })
    )
    expect(screen.getByRole("table")).toHaveTextContent("Cluster Coordinator")
    expect(screen.getByRole("table")).not.toHaveTextContent(
      "Dzongkhag Coordinator"
    )
    await user.click(screen.getByRole("button", { name: "Application type" }))
    await user.click(
      await screen.findByRole("menuitemradio", {
        name: "Dzongkhag Coordinator",
      })
    )
    expect(screen.getByText("No matching results")).toBeVisible()
    await user.click(
      screen.getAllByRole("button", { name: "Clear filters" })[0]
    )
    expect(screen.getByRole("table")).toHaveTextContent("Dzongkhag Coordinator")
  })
  it("previews both submitted documents in the applicant view", async () => {
    state.applications = [
      {
        id: "app-1",
        application_type: "ADMINISTRATIVE_AREA",
        status: "PENDING",
        reason: "Help",
        supporting_file_id: "letter",
        psea_certificate_file_id: "psea",
      },
    ]
    const list = renderWithProviders(<MyCoordinatorApplicationsPage />)
    const user = userEvent.setup()
    await user.click(
      screen.getAllByRole("button", { name: "Actions for application" })[0]
    )
    expect(
      await screen.findByRole("menuitem", { name: "View details" })
    ).toHaveAttribute("href", "/dashboard/my-coordinator-applications/app-1")
    expect(state.read).not.toHaveBeenCalled()
    list.unmount()
    renderWithProviders(
      <MyCoordinatorApplicationDetailsPage applicationId="app-1" />
    )
    expect(state.read).toHaveBeenCalledWith(
      "/api/v1/me/coordinator-applications/app-1",
      { signal: expect.any(AbortSignal) }
    )
    expect(
      await screen.findByTitle("Expression of interest preview")
    ).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Select document" }))
    await user.click(
      await screen.findByRole("menuitem", { name: "PSEA certificate" })
    )
    expect(await screen.findByTitle("PSEA certificate preview")).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Back" }))
    expect(state.push).toHaveBeenCalledWith(
      "/dashboard/my-coordinator-applications"
    )
  })
  it("submits a PSEA certificate from the approved application", async () => {
    const application = {
      id: "approved",
      application_type: "ADMINISTRATIVE_AREA",
      status: "APPROVED",
      reason: "Help",
      supporting_file_id: "letter",
      psea_certificate_file_id: null,
    }
    state.applications = [application]
    state.upload.mockResolvedValue("certificate-id")
    state.request.mockResolvedValue({
      ...application,
      psea_certificate_file_id: "certificate-id",
      psea_status: "PENDING",
    })
    renderWithProviders(
      <MyCoordinatorApplicationDetailsPage applicationId="approved" />
    )
    const user = userEvent.setup()
    await screen.findByLabelText(/PSEA test certificate/)
    const file = new File(["%PDF-1.4"], "certificate.pdf", {
      type: "application/pdf",
    })
    vi.spyOn(file, "slice").mockReturnValue({
      arrayBuffer: async () => new TextEncoder().encode("%PDF-").buffer,
    } as Blob)
    await user.upload(screen.getByLabelText(/PSEA test certificate/), file)
    const submit = screen.getByRole("button", {
      name: "Submit PSEA certificate",
    })
    await waitFor(() => expect(submit).toBeEnabled())
    await user.click(submit)
    expect(
      await screen.findByText("Your PSEA certificate is awaiting review.")
    ).toBeVisible()
    expect(state.upload).toHaveBeenCalledWith(
      file,
      "COORDINATOR_DOCUMENT",
      "person"
    )
    expect(state.request).toHaveBeenCalledWith(
      "/me/coordinator-applications/approved/psea-certificate",
      "PUT",
      { psea_certificate_file_id: "certificate-id" }
    )
  })

  it("offers cancellation from the application menu with confirmation", async () => {
    state.applications = [
      {
        id: "app-1",
        application_type: "ADMINISTRATIVE_AREA",
        status: "PENDING",
      },
    ]
    renderWithProviders(<MyCoordinatorApplicationsPage />)
    const user = userEvent.setup()
    await user.click(
      screen.getAllByRole("button", { name: "Actions for application" })[0]
    )
    await user.click(
      await screen.findByRole("menuitem", { name: "Cancel application" })
    )
    expect(await screen.findByText("Cancel this application?")).toBeVisible()
    expect(state.request).not.toHaveBeenCalled()
  })
  it("keeps application details open while confirming cancellation", async () => {
    state.applications = [
      {
        id: "app-1",
        application_type: "ADMINISTRATIVE_AREA",
        status: "PENDING",
      },
    ]
    renderWithProviders(
      <MyCoordinatorApplicationDetailsPage applicationId="app-1" />
    )
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole("button", { name: "Cancel application" })
    )
    expect(await screen.findByText("Cancel this application?")).toBeVisible()
    expect(
      screen.getByText(
        "View your submitted information and application status."
      )
    ).toBeInTheDocument()
    expect(state.request).not.toHaveBeenCalled()
    await user.click(screen.getByRole("button", { name: "Keep application" }))
    expect(
      screen.getByRole("heading", { name: "Coordinator application" })
    ).toBeVisible()
  })
  it("opens a previously saved application on one form and validates all fields", async () => {
    state.request.mockResolvedValue({
      id: "draft",
      version: 2,
      step: "application",
      data: { designation: "Teacher", reason: "" },
      request_organization: false,
      file_names: {},
      updated_at: "today",
    })
    renderWithProviders(<CoordinatorApplicationForm kind="dzongkhag" />)
    expect(await screen.findByLabelText(/Current designation/)).toHaveValue(
      "Teacher"
    )
    expect(screen.getByLabelText(/Why would you like/)).toBeVisible()
    expect(
      screen.queryByLabelText(/Relevant experience/)
    ).not.toBeInTheDocument()
    expect(screen.getByText("Dzongkhag to coordinate")).toBeVisible()
    expect(
      screen.queryByRole("navigation", { name: "Application progress" })
    ).not.toBeInTheDocument()
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /Submit application/ }))
    expect(
      await screen.findByText("Tell us why you would like to apply.")
    ).toBeVisible()
    expect(screen.getByText("Select a Dzongkhag to coordinate.")).toBeVisible()
    expect(
      screen.getByText("Add your expression of interest / appointment letter.")
    ).toBeVisible()
    expect(
      screen.queryByLabelText(/PSEA test certificate/)
    ).not.toBeInTheDocument()
    expect(state.request).toHaveBeenCalledTimes(1)
  })
  it("submits a completed saved draft without a review screen", async () => {
    const draft = {
      id: "draft",
      version: 2,
      step: "review",
      data: {
        designation: "Teacher",
        reason: "Help my community",
        dzongkhag: "d62bde4c-5da5-48e1-ab76-6483eb31fd39",
      },
      request_organization: false,
      file_names: {
        supporting_file_id: "letter.pdf",
        psea_certificate_file_id: "psea.pdf",
      },
      supporting_file_id: "letter-id",
      psea_certificate_file_id: "psea-id",
      updated_at: "today",
    }
    state.request.mockImplementation(async (path: string, method: string) => {
      if (path === "/coordinator-applications" && method === "POST")
        return { status: "PENDING" }
      return draft
    })
    renderWithProviders(<CoordinatorApplicationForm kind="dzongkhag" />)
    const submit = await screen.findByRole("button", {
      name: "Submit application",
    })
    await userEvent.setup().click(submit)
    expect(
      await screen.findByRole("heading", { name: "Application submitted" })
    ).toBeVisible()
    expect(state.request).toHaveBeenCalledWith(
      "/coordinator-applications",
      "POST",
      expect.objectContaining({
        supporting_file_id: "letter-id",
      })
    )
    expect(
      screen.queryByText("Review your application.")
    ).not.toBeInTheDocument()
  })
})
