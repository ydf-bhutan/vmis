import { screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"
import { Tabs } from "@/components/ui/tabs"
import type { EventDetailsTabsContext } from "@/features/events/components/event-details/event-details-tabs-context"
import { EventReportTab } from "@/features/events/components/event-details/event-report-tab"
import { renderWithProviders } from "@/tests/render"

const submittedAt = "2026-12-23T09:00:00Z"

function renderReport(
  action: "WITHDRAW" | "REQUEST_CHANGES" | null,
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
        is_revision: Boolean(resetReportEditor),
        status: resetReportEditor ? "DRAFT" : action ? "SUBMITTED" : "APPROVED",
        revision_action: action,
        submitted_at: submittedAt,
        last_edited_at: submittedAt,
        resubmitted_at: submittedAt,
        activity: [
          {
            action: "submit",
            actor_name: "Coordinator",
            occurred_at: "2026-12-22T09:00:00Z",
          },
          {
            action: "resubmit",
            actor_name: "Coordinator",
            occurred_at: submittedAt,
          },
          ...(!action
            ? [
                {
                  action: "approve",
                  actor_name: "Pema Dorji",
                  actor_email: "pema@example.test",
                  occurred_at: "2026-12-24T10:30:00Z",
                },
              ]
            : []),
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

it("offers only a change request after review", async () => {
  const user = userEvent.setup()
  const revise = renderReport("REQUEST_CHANGES")
  expect(screen.queryByText("Edit report")).toBeNull()
  await user.click(screen.getByRole("button", { name: "Request changes" }))
  const dialog = within(await screen.findByRole("alertdialog"))
  await user.click(dialog.getByRole("button", { name: "Request changes" }))
  expect(revise).toHaveBeenCalledWith({
    action: "REQUEST_CHANGES",
    submitted_at: submittedAt,
  })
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
  expect(screen.getByText(/Last edited/)).toBeVisible()
  expect(within(history).getByText("First submitted")).toBeVisible()
  expect(within(history).getByText("Resubmitted")).toBeVisible()
  const approval = within(history).getAllByRole("listitem").at(-1)!
  expect(approval).toHaveTextContent("Approved")
  expect(approval).toHaveTextContent("Pema Dorji")
  expect(approval).toHaveTextContent("pema@example.test")
  expect(approval).toHaveTextContent("PD")
  expect(approval).toHaveTextContent("2026-12-24T10:30:00Z")
  expect(screen.getByText("Download report")).toBeVisible()
  expect(screen.queryByText(/Edit report|Request changes/)).toBeNull()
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
