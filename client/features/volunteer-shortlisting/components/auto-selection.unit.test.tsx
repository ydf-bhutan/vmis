import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"
import { applySelection, previewSelection } from "../api/shortlists-api"
import { AutoSelection } from "./auto-selection"

vi.mock("../api/shortlists-api", () => ({
  previewSelection: vi.fn(),
  applySelection: vi.fn(),
  downloadSelectionReport: vi.fn(),
}))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "owner" } }),
}))

it("reviews full-pool counts before applying the ranked selection", async () => {
  const completed = {
    id: "run",
    method: "ranked" as const,
    eligible_count: 53,
    selected_count: 20,
    capacity: 20,
    applied_at: "2026-11-29T10:00:00Z",
  }
  const onApplied = vi.fn()
  vi.mocked(previewSelection).mockResolvedValue({
    digest: "preview-digest",
    eligible_count: 53,
    selected_count: 20,
    criteria_labels: { skill_id: "First aid" },
  })
  vi.mocked(applySelection).mockResolvedValue(completed)

  render(
    <QueryClientProvider client={new QueryClient()}>
      <AutoSelection
        id="shortlist"
        version={4}
        criteria={{ skill_id: "skill" }}
        disabled={false}
        onApplied={onApplied}
      />
    </QueryClientProvider>
  )
  const user = userEvent.setup()
  await user.click(screen.getByRole("button", { name: "Auto-select" }))
  await user.click(screen.getByRole("radio", { name: "Rank volunteers" }))
  await user.type(screen.getByLabelText("Number of places"), "20")
  await user.click(screen.getByRole("button", { name: "Preview selection" }))
  expect(
    await screen.findByText("53 eligible, 20 selected, 33 waitlisted")
  ).toBeVisible()
  expect(screen.getByText("First aid")).toBeVisible()
  expect(applySelection).not.toHaveBeenCalled()

  await user.click(screen.getByRole("button", { name: "Run selection" }))
  const policy = {
    version: 4,
    method: "ranked",
    capacity: 20,
    criteria: { skill_id: "skill" },
    rationale: "",
    ranking: [],
  }
  expect(previewSelection).toHaveBeenCalledWith("shortlist", policy)
  expect(applySelection).toHaveBeenCalledWith(
    "shortlist",
    policy,
    expect.any(String),
    "preview-digest",
    undefined,
    undefined
  )
  expect(onApplied).toHaveBeenCalledWith(completed)
})
