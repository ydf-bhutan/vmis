import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"

import { authenticatedApiRequest } from "@/lib/api/authenticated-request"

import { YviaPeriodSection } from "./yvia-period-section"

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "fixture-coordinator" } }),
}))
vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiRequest: vi.fn(),
  authenticatedApiBlobRequest: vi.fn(),
}))

it("shows a Vimo suggestion separately and submits the edited version using the selected period", async () => {
  const draft = {
    report_id: null,
    version: 0,
    status: "DRAFT",
    organization: "Fixture School",
    narrative: {
      overview: "",
      achievements: "",
      challenges: "",
      opportunities: "",
      upcoming_plans: "",
      funds_raised: null,
      funds_received: null,
      expenditure: null,
    },
    review_comment: null,
    actions: ["save", "submit"],
    evidence: {
      activities: [
        {
          event_id: "fixture-event",
          title: "Fixture activity",
          day: "2026-01-05",
          male: 1,
          female: 2,
          total: 3,
          shared: false,
          outcomes: "",
          annexes: [],
        },
      ],
      missing_reports: 0,
      new_volunteers: 1,
      cumulative_volunteers: 22,
      new_coordinators: 0,
      cumulative_coordinators: 2,
    },
  }
  let payload: unknown
  vi.mocked(authenticatedApiRequest).mockImplementation(
    async (path, options) => {
      if (path.includes("/list?"))
        return {
          data: [],
          meta: { has_next: false, has_previous: false },
        }
      if (path.includes("/draft-overview?"))
        return {
          data: { overview: "One activity recorded three attendances." },
        }
      if (path.includes("report_id=fixture-report-id"))
        return {
          data: {
            ...draft,
            report_id: "fixture-report-id",
            status: "DZONGKHAG_REVIEW",
            version: 2,
            actions: [],
          },
        }
      if (options?.method === "PUT") {
        payload = JSON.parse(String(options.body))
        return {
          data: {
            ...draft,
            report_id: "fixture-report-id",
            status: "DZONGKHAG_REVIEW",
            version: 2,
            actions: [],
          },
        }
      }
      return { data: draft }
    }
  )
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <YviaPeriodSection
        filters={{
          organization_id: "fixture-school",
          date_from: "2026-01-01",
          date_to: "2026-01-31",
          period: "monthly",
          dzongkhag_id: "",
          event_type_id: "",
          event_status: "",
        }}
        onSelect={vi.fn()}
      />
    </QueryClientProvider>
  )

  const user = userEvent.setup()
  await user.click(screen.getByRole("button", { name: "Create report" }))
  await user.click(
    await screen.findByRole("button", { name: "Draft overview with Vimo" })
  )
  expect(screen.getByRole("textbox", { name: "Overview" })).toHaveValue("")
  expect(screen.getByText("Missing outcomes and annexes")).toBeVisible()
  await user.click(await screen.findByRole("button", { name: "Use overview" }))
  expect(screen.getByRole("textbox", { name: "Overview" })).toHaveValue(
    "One activity recorded three attendances."
  )
  await user.click(screen.getByRole("button", { name: "Submit for review" }))
  await waitFor(() =>
    expect(payload).toEqual(
      expect.objectContaining({
        action: "submit",
        version: 0,
        narrative: expect.objectContaining({
          overview: "One activity recorded three attendances.",
        }),
      })
    )
  )
  expect(await screen.findByText("Review")).toBeVisible()
})

it("keeps the Cluster Coordinator report page focused on submitted documents", async () => {
  const report = {
    report_id: "report-a1b2c3d4",
    version: 1,
    status: "DRAFT",
    organization: "Fixture School",
    narrative: {
      overview: "",
      achievements: "",
      challenges: "",
      opportunities: "",
      upcoming_plans: "",
      funds_raised: null,
      funds_received: null,
      expenditure: null,
      attachment_file_id: null,
    },
    attachment: null,
    review_comment: null,
    actions: ["save", "submit"],
    evidence: {
      activities: [],
      missing_reports: 0,
      new_volunteers: 0,
      cumulative_volunteers: 0,
      new_coordinators: 1,
      cumulative_coordinators: 1,
    },
  }
  vi.mocked(authenticatedApiRequest).mockImplementation(
    async (path, options) => {
      if (options?.method === "DELETE")
        return { message: "Draft report deleted" }
      if (path.includes("/list?"))
        return {
          data: [
            {
              report_id: "report-a1b2c3d4",
              organization_id: "fixture-school",
              organization: "Fixture School",
              date_from: "2026-01-01",
              date_to: "2026-01-31",
              status: "DRAFT",
              attachment: null,
              can_delete: true,
            },
          ],
          meta: { has_next: false, has_previous: false },
        }
      return { data: report }
    }
  )
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <YviaPeriodSection
        filters={{
          organization_id: "fixture-school",
          date_from: "2026-01-01",
          date_to: "2026-01-31",
          period: "monthly",
          dzongkhag_id: "",
          event_type_id: "",
          event_status: "",
        }}
        onSelect={vi.fn()}
        title="My Reports"
        uploadOnly
      />
    </QueryClientProvider>
  )

  const user = userEvent.setup()
  await user.click(
    await screen.findByRole("button", {
      name: "Actions for Fixture School report",
    })
  )
  await user.click(
    await screen.findByRole("menuitem", { name: "Manage report" })
  )
  expect(await screen.findByText("Completed report (PDF)")).toBeVisible()
  expect(screen.queryByText("Programme registrations")).toBeNull()
  expect(screen.queryByText("Open report")).toBeNull()
  expect(screen.queryByText("Open period")).toBeNull()
  expect(screen.queryByText("#report-a1b2c3d4")).toBeNull()
  expect(screen.queryByRole("heading", { name: "Saved reports" })).toBeNull()

  await user.click(
    screen.getByRole("button", {
      name: "Actions for Fixture School report",
    })
  )
  await user.click(
    await screen.findByRole("menuitem", { name: "Delete report" })
  )
  expect(await screen.findByText("Delete this report?")).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Delete report" }))
  await waitFor(() =>
    expect(authenticatedApiRequest).toHaveBeenCalledWith(
      expect.stringContaining("report_id=report-a1b2c3d4"),
      expect.objectContaining({ method: "DELETE" })
    )
  )

  await user.click(screen.getByRole("button", { name: "Create report" }))
  expect(screen.getByRole("button", { name: "Continue" })).toBeVisible()
})
