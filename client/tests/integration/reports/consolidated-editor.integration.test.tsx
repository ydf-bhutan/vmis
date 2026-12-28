import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw"
import { expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { ConsolidatedReportEditor } from "@/features/reports/components/consolidated-report-editor"
import type {
  ConsolidatedReportInput,
  ReportFilters,
} from "@/features/reports/types"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))

it("keeps newer edits after a first save and uses the acknowledged report ID when refresh fails", async () => {
  const origin = "https://api.vmis.test"
  const endpoint = `${origin}/api/v1/admin/reports/consolidated`
  const filters: ReportFilters = {
    period: "monthly",
    date_from: "2026-10-01",
    date_to: "2026-10-31",
    dzongkhag_id: "dzongkhag-1",
    organization_id: "",
    event_type_id: "",
    event_status: "",
  }
  const preview = {
    dzongkhag_id: filters.dzongkhag_id,
    dzongkhag_name: "Thimphu",
    date_from: filters.date_from,
    date_to: filters.date_to,
    title: "October report",
    activities: "",
    achievements: "",
    challenges: "",
    recommendations: "",
    remarks: "",
    stats: { source_reports: 0, relevant_events: 0, reporting_schools: 0 },
    sources: [],
  }
  const creating = Promise.withResolvers<ConsolidatedReportInput>()
  const completion = Promise.withResolvers<void>()
  const updating = Promise.withResolvers<ConsolidatedReportInput>()
  let saved = false
  setAccessToken("synthetic-report-account")
  server.use(
    http.get(`${origin}/api/v1/auth/me`, () =>
      HttpResponse.json({ data: { id: "report-owner" } })
    ),
    http.get(`${endpoint}/preview`, () =>
      saved
        ? HttpResponse.json(
            { detail: "Preview temporarily unavailable" },
            { status: 503 }
          )
        : HttpResponse.json({ data: preview })
    ),
    http.post(endpoint, async ({ request }) => {
      const input = (await request.json()) as ConsolidatedReportInput
      creating.resolve(input)
      await completion.promise
      saved = true
      return HttpResponse.json({
        data: { ...preview, ...input, id: "draft-1", status: "DRAFT" },
      })
    }),
    http.put(`${endpoint}/draft-1`, async ({ request }) => {
      const input = (await request.json()) as ConsolidatedReportInput
      updating.resolve(input)
      return HttpResponse.json({
        data: { ...preview, ...input, id: "draft-1", status: "DRAFT" },
      })
    })
  )

  const user = userEvent.setup()
  renderWithProviders(<ConsolidatedReportEditor filters={filters} />)
  const activities = await screen.findByRole("textbox", { name: "Activities" })
  const save = screen.getByRole("button", { name: "Save draft" })
  await user.type(activities, "First version")
  await user.click(save)
  try {
    expect((await creating.promise).activities).toBe("First version")
    await user.type(activities, " with newer edits")
  } finally {
    completion.resolve()
  }

  await screen.findByText("Could not refresh the report.")
  await waitFor(() => expect(save).toBeEnabled())
  expect(activities).toHaveFocus()
  expect(activities).toHaveValue("First version with newer edits")
  await user.click(save)
  expect((await updating.promise).activities).toBe(
    "First version with newer edits"
  )
})
