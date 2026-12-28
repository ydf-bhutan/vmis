import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it, vi } from "vitest"
import { Tabs } from "@/components/ui/tabs"
import { setAccessToken } from "@/features/auth/lib/access-token"
import type { EventDetailsTabsContext } from "@/features/events/components/event-details/event-details-tabs-context"
import { EventReportTab } from "@/features/events/components/event-details/event-report-tab"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const submittedAt = "2026-12-23T09:00:00Z"

function renderReport(
  action: "WITHDRAW" | "RETURN" | null,
  resetReportEditor?: () => void
) {
  const reviseReport = vi.fn()
  const context = {
    event: { title: "Workshop", registered_count: 1, participated_count: 1 },
    reportAvailable: true,
    canManageReport: true,
    canSubmitReport: Boolean(resetReportEditor),
    resetReportEditor,
    access: { can: () => true },
    reportAdditionalFields: {},
    reportBudget: {},
    reportSummaryValue: "",
    reportResultsValue: "",
    evidenceFiles: [],
    reviseReport,
    formatDate: (date: string) => date,
    reportQuery: {
      data: {
        id: "report-1",
        can_return: action === "RETURN",
        is_revision: Boolean(resetReportEditor),
        status: resetReportEditor ? "DRAFT" : action ? "SUBMITTED" : "APPROVED",
        revision_action: action === "WITHDRAW" ? action : null,
        submitted_at: submittedAt,
        activity: [
          {
            action: "submit",
            actor_name: "Coordinator",
            occurred_at: "2026-12-22T09:00:00Z",
          },
          {
            action: "return",
            reason: "Add the attendance figures.",
            actor_name: "Pema Dorji",
            actor_email: "pema@example.test",
            occurred_at: "2026-12-22T10:30:00Z",
          },
          {
            action: "resubmit",
            changes: [],
            actor_name: "Coordinator",
            occurred_at: submittedAt,
          },
        ],
        attachments: [],
      },
    },
  } as unknown as EventDetailsTabsContext
  renderWithProviders(
    <Tabs defaultValue="report">
      <EventReportTab context={context} />
    </Tabs>
  )
  return reviseReport
}

it("requires confirmation before returning the displayed submission to draft", async () => {
  const user = userEvent.setup()
  const revise = renderReport("WITHDRAW")
  const edit = screen.getByRole("button", { name: "Edit report" })
  await user.click(edit)
  await user.click(screen.getByRole("button", { name: "Cancel" }))
  expect(revise).not.toHaveBeenCalled()
  await user.click(edit)
  const dialog = within(await screen.findByRole("alertdialog"))
  await user.click(dialog.getByRole("button", { name: "Continue editing" }))
  expect(revise).toHaveBeenCalledWith({
    action: "WITHDRAW",
    submitted_at: submittedAt,
  })
})

it("requires a reason before a reviewer returns the report", async () => {
  const user = userEvent.setup()
  setAccessToken("synthetic-access-token")
  const transitions: unknown[] = []
  server.use(
    http.post(
      "https://api.vmis.test/api/v1/admin/reports/report-1/transition",
      async ({ request }) => {
        transitions.push(await request.json())
        return HttpResponse.json({ data: {} })
      }
    )
  )
  const revise = renderReport("RETURN")
  expect(screen.queryByText("Edit report")).toBeNull()
  await user.click(screen.getByRole("button", { name: "Return for changes" }))
  const dialog = within(await screen.findByRole("alertdialog"))
  const submit = dialog.getByRole("button", { name: "Return for changes" })
  expect(submit).toBeDisabled()
  await user.type(
    dialog.getByLabelText("Reason for return"),
    "Add the attendance figures."
  )
  await user.click(submit)
  await waitFor(() =>
    expect(transitions).toEqual([
      {
        action: "RETURN",
        comment: "Add the attendance figures.",
        submitted_at: submittedAt,
      },
    ])
  )
  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull())
  expect(revise).not.toHaveBeenCalled()
})

it("opens report sections independently and keeps the timeline last", async () => {
  const user = userEvent.setup()
  renderReport(null)
  const timeline = screen.getByRole("button", { name: /Timeline/ })
  expect(timeline).toHaveAttribute("aria-expanded", "false")
  for (const name of [
    /Report details/,
    /Results and challenges/,
    /Budget and next steps/,
  ]) {
    await user.click(screen.getByRole("button", { name }))
  }
  const headings = screen.getAllByRole("heading", { level: 4 })
  expect(headings.map((heading) => heading.textContent?.split(".")[0])).toEqual(
    ["1", "2", "3", "4", "5", "6", "7", "8", "9"]
  )
  await user.click(timeline)
  const history = await screen.findByRole("list", { name: "Report history" })
  const [submitted, returned, resubmitted, ...rest] =
    within(history).getAllByRole("listitem")
  expect(rest).toHaveLength(0)
  expect(submitted).toHaveTextContent("Submitted")
  expect(returned).toHaveTextContent("Returned for corrections")
  expect(returned).toHaveTextContent("Pema Dorji")
  expect(returned).toHaveTextContent("pema@example.test")
  expect(returned).toHaveTextContent("PD")
  expect(returned).toHaveTextContent("2026-12-22T10:30:00Z")
  expect(returned).toHaveTextContent("Add the attendance figures.")
  expect(resubmitted).toHaveTextContent("Resubmitted")
  expect(resubmitted).toHaveTextContent("No report fields changed.")
  expect(screen.getByText("Download report")).toBeVisible()
  expect(screen.queryByText(/Edit report|Return for changes/)).toBeNull()
})

it("can keep editing or discard local edits and reopen the saved draft", async () => {
  const user = userEvent.setup()
  const reset = vi.fn()
  const revise = renderReport(null, reset)
  const click = async (name: string) =>
    user.click(await screen.findByRole("button", { name }))
  await click("Cancel")
  await click("Keep editing")
  expect(reset).not.toHaveBeenCalled()
  await click("Cancel")
  await click("Discard changes")
  expect(reset).toHaveBeenCalledOnce()
  await click("Edit report")
  expect(await screen.findByRole("button", { name: "Previous" })).toBeDisabled()
  expect(revise).not.toHaveBeenCalled()
})
