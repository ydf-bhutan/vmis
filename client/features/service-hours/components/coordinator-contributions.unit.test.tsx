import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, expect, it, vi } from "vitest"
import {
  decideContribution,
  listContributions,
  submitContribution,
  type CoordinatorContribution,
} from "../api"
import { CoordinatorContributions } from "./coordinator-contributions"

const account = vi.hoisted(() => ({ id: "contributor" }))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: account }),
}))
vi.mock("../api", () => ({
  assignContributor: vi.fn(),
  decideContribution: vi.fn(),
  listContributions: vi.fn(),
  submitContribution: vi.fn(),
}))

const item: CoordinatorContribution = {
  contribution_type: "COORDINATOR_CONTRIBUTION",
  event_id: "event",
  event_title: "Youth forum",
  event_ended: true,
  event_cancelled: false,
  user_id: "contributor",
  email: "contributor@example.test",
  status: "CHANGES_REQUESTED",
  description: "Facilitated the event",
  feedback: "Clarify the preparation",
  intervals: [{ start: "2026-01-01T09:00:00Z", end: "2026-01-01T11:00:00Z" }],
  version: 3,
  hours: 2,
  history: [],
}

function renderPanel(eventId?: string) {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <CoordinatorContributions eventId={eventId} canReview />
    </QueryClientProvider>
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  account.id = "contributor"
})

it("prefills a returned contribution and submits its current version", async () => {
  vi.mocked(listContributions).mockResolvedValue({
    items: [item],
    has_next: false,
  })
  renderPanel()
  expect(await screen.findByText(/Clarify the preparation/)).toBeInTheDocument()
  fireEvent.change(screen.getByLabelText("What did you do?"), {
    target: { value: "Prepared materials and facilitated the event" },
  })
  fireEvent.click(screen.getByRole("button", { name: "Submit for review" }))
  await waitFor(() =>
    expect(submitContribution).toHaveBeenCalledWith(
      "event",
      3,
      "Prepared materials and facilitated the event",
      [{ start: "2026-01-01T09:00:00.000Z", end: "2026-01-01T11:00:00.000Z" }]
    )
  )
})

it("gives an independent reviewer decision controls and requires feedback for changes", async () => {
  account.id = "reviewer"
  vi.mocked(listContributions).mockResolvedValue({
    items: [{ ...item, status: "PENDING", version: 4 }],
    has_next: false,
  })
  renderPanel("event")
  const requestChanges = await screen.findByRole("button", {
    name: "Request changes",
  })
  expect(requestChanges).toBeDisabled()
  fireEvent.change(screen.getByLabelText("Reviewer feedback"), {
    target: { value: "Include your preparation times." },
  })
  fireEvent.click(requestChanges)
  await waitFor(() =>
    expect(decideContribution).toHaveBeenCalledWith(
      "event",
      "contributor",
      4,
      "CHANGES_REQUESTED",
      "Include your preparation times."
    )
  )
})

it("hides decision controls on the reviewer's own contribution", async () => {
  vi.mocked(listContributions).mockResolvedValue({
    items: [{ ...item, status: "PENDING" }],
    has_next: false,
  })
  renderPanel("event")
  expect(
    await screen.findByText(
      "Another authorized reviewer must review your hours."
    )
  ).toBeInTheDocument()
  expect(
    screen.queryByRole("button", { name: "Verify hours" })
  ).not.toBeInTheDocument()
})
