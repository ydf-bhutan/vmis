import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { StrictMode, createRef } from "react"
import { act, render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"
import {
  applySelection,
  downloadSelectionReport,
  interpretShortlistRequest,
  listSelectionResults,
  previewSelection,
} from "../api/shortlists-api"
import { VimoShortlistSearch, type ShortlistChatHandle } from "./find-with-vimo"

vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "owner" } }),
}))
vi.mock("../api/shortlists-api", () => ({
  interpretShortlistRequest: vi.fn(),
  previewSelection: vi.fn(),
  applySelection: vi.fn(),
  listSelectionResults: vi.fn(),
  downloadSelectionReport: vi.fn(),
}))

it("uses the shared composer for an embedded shortlist in strict mode", async () => {
  vi.mocked(interpretShortlistRequest).mockReset().mockResolvedValue({
    outcome: "clarify",
    question: "How should I apply 20 hours?",
    hours_to_clarify: "20",
    skill_options: [],
    assignment_type: null,
    skill_id: null,
    skill_name: null,
    min_hours: null,
    max_hours: null,
    method: null,
    capacity: null,
  })
  const chatRef = createRef<ShortlistChatHandle>()
  render(
    <StrictMode>
      <QueryClientProvider client={new QueryClient()}>
        <VimoShortlistSearch
          pathname="/shortlist"
          id="list"
          kind="volunteer"
          selection={{ version: 1, onApplied: vi.fn() }}
          embedded
          chatRef={chatRef}
          initialRequest="Pick two volunteers with 20 hours"
          hideInitialTurn
        />
      </QueryClientProvider>
    </StrictMode>
  )
  await screen.findByRole("button", { name: "At least 20 hours" })
  expect(interpretShortlistRequest).toHaveBeenCalledTimes(1)
  expect(
    screen.queryByRole("textbox", { name: "Shortlist criteria" })
  ).not.toBeInTheDocument()
  expect(chatRef.current).not.toBeNull()
})

it("keeps each clarification reply between repeated shortlist prompts", async () => {
  const request = "Select 3 volunteers from my neighborhood"
  const reply = "Which catalog location should I use?"
  vi.mocked(interpretShortlistRequest).mockReset().mockResolvedValue({
    outcome: "clarify",
    question: reply,
    assignment_type: null,
    skill_id: null,
    skill_name: null,
    min_hours: null,
    max_hours: null,
    method: null,
    capacity: null,
    hours_to_clarify: null,
    skill_options: [],
  })
  const chatRef = createRef<ShortlistChatHandle>()
  render(
    <QueryClientProvider client={new QueryClient()}>
      <VimoShortlistSearch
        pathname="/shortlist"
        id="list"
        kind="volunteer"
        selection={{ version: 1, onApplied: vi.fn() }}
        embedded
        chatRef={chatRef}
      />
    </QueryClientProvider>
  )
  await act(async () => {
    expect(chatRef.current?.submit(request)).toBe(true)
  })
  await screen.findByText(reply)
  await act(async () => {
    expect(chatRef.current?.submit(request)).toBe(true)
  })
  const transcript = screen.getByRole("log", { name: "Shortlist conversation" })
  expect(Array.from(transcript.children, (turn) => turn.textContent)).toEqual([
    `You: ${request}`,
    `Vimo: ${reply}`,
    `You: ${request}`,
    `Vimo: ${reply}`,
  ])
})

it.each([
  { button: "Review all eligible volunteers", method: "all", capacity: null },
  { button: "Rank for limited places", method: "ranked", capacity: 3 },
])(
  "previews the proposed criteria with $button",
  async ({ button, method, capacity }) => {
    vi.mocked(interpretShortlistRequest).mockReset().mockResolvedValue({
      outcome: "match",
      assignment_type: null,
      skill_id: null,
      skill_name: null,
      min_hours: "20",
      max_hours: null,
      method: null,
      capacity: null,
      needs_input: true,
      question:
        "How many places should I draw, or should I select all eligible volunteers?",
      hours_to_clarify: null,
      skill_options: [],
    })
    vi.mocked(previewSelection)
      .mockReset()
      .mockResolvedValue({
        digest: "digest",
        eligible_count: 3,
        selected_count: 3,
        criteria_labels: { min_hours: "20" },
      })
    vi.mocked(applySelection).mockClear()
    render(
      <QueryClientProvider client={new QueryClient()}>
        <VimoShortlistSearch
          pathname="/shortlist"
          id="list"
          kind="volunteer"
          selection={{ version: 1, onApplied: vi.fn() }}
          embedded
          initialRequest="Help me shortlist volunteers with at least 20 verified volunteer hours."
        />
      </QueryClientProvider>
    )

    const user = userEvent.setup()
    await user.click(await screen.findByRole("button", { name: button }))
    expect(previewSelection).not.toHaveBeenCalled()
    if (capacity) {
      await user.type(
        screen.getByLabelText("Number of places"),
        String(capacity)
      )
    } else {
      expect(
        screen.getByRole("radio", { name: "Select all eligible" })
      ).toBeChecked()
      expect(
        screen.queryByLabelText("Number of places")
      ).not.toBeInTheDocument()
    }
    await user.click(screen.getByRole("button", { name: "Preview selection" }))
    expect(
      await screen.findByRole("button", { name: "Run selection" })
    ).toBeVisible()
    expect(previewSelection).toHaveBeenCalledWith("list", {
      version: 1,
      criteria: { min_hours: "20" },
      method,
      capacity,
      rationale: "",
      ranking: [],
    })
    expect(applySelection).not.toHaveBeenCalled()
  }
)

it("previews on request and waits for an explicit confirmation", async () => {
  vi.mocked(previewSelection).mockClear()
  vi.mocked(applySelection).mockClear()
  vi.mocked(previewSelection).mockResolvedValue({
    digest: "digest",
    eligible_count: 4,
    selected_count: 3,
    criteria_labels: { min_hours: "20" },
  })
  vi.mocked(interpretShortlistRequest).mockReset().mockResolvedValue({
    outcome: "match",
    assignment_type: null,
    skill_id: null,
    skill_name: null,
    min_hours: "20",
    max_hours: null,
    method: "ranked",
    capacity: 3,
    question: null,
    hours_to_clarify: null,
    skill_options: [],
    review_requested: true,
  })
  const chatRef = createRef<ShortlistChatHandle>()
  render(
    <QueryClientProvider client={new QueryClient()}>
      <VimoShortlistSearch
        pathname="/shortlist"
        id="list"
        kind="volunteer"
        selection={{ version: 1, onApplied: vi.fn() }}
        embedded
        chatRef={chatRef}
        initialProposal={{ method: "ranked", capacity: 3, minHours: "20" }}
      />
    </QueryClientProvider>
  )
  await act(async () => {
    expect(chatRef.current?.submit("okay select")).toBe(true)
  })
  expect(
    await screen.findByRole("button", { name: "Run selection" })
  ).toBeVisible()
  expect(previewSelection).toHaveBeenCalledOnce()
  expect(applySelection).not.toHaveBeenCalled()
})

it("keeps both cutoff ties open through an explanation and accepts typed decisions", async () => {
  const ref = createRef<ShortlistChatHandle>()
  vi.mocked(interpretShortlistRequest)
    .mockReset()
    .mockRejectedValueOnce(new Error("Temporary connection failure"))
    .mockResolvedValue({
      outcome: "inform",
      reply: "The waitlist holds alternates for the same shortlist.",
      question: null,
      assignment_type: null,
      skill_id: null,
      skill_name: null,
      min_hours: null,
      max_hours: null,
      method: null,
      capacity: null,
      hours_to_clarify: null,
      skill_options: [],
    })
  const tied = [
    { id: "a", name: "Candidate A", username: "candidate-a" },
    { id: "b", name: "Candidate B", username: "candidate-b" },
    { id: "c", name: "Candidate C", username: "candidate-c" },
  ]
  vi.mocked(previewSelection).mockReset().mockResolvedValue({
    digest: "tie-digest",
    eligible_count: 3,
    selected_count: 1,
    waitlisted_count: 1,
    criteria_labels: {},
    tie_count: 3,
    tie_places: 1,
    tie_candidates: tied,
    waitlist_tie_count: 3,
    waitlist_tie_places: 1,
    waitlist_tie_candidates: tied,
  })
  vi.mocked(applySelection).mockReset().mockResolvedValue({
    id: "revised",
    method: "ranked",
    capacity: 1,
    eligible_count: 3,
    selected_count: 1,
    waitlist_capacity: 1,
    applied_at: "2026-11-30T10:00:00Z",
  })
  const policy = {
    version: 4,
    method: "ranked" as const,
    capacity: 1,
    waitlist_capacity: 1,
    criteria: {},
    rationale: "",
    ranking: ["verified_hours"] as "verified_hours"[],
  }
  const onApplied = vi.fn()
  render(
    <QueryClientProvider client={new QueryClient()}>
      <VimoShortlistSearch
        pathname="/shortlist"
        id="list"
        kind="volunteer"
        embedded
        chatRef={ref}
        initialProposal={{ method: "ranked", capacity: 1 }}
        initialPreview={policy}
        selection={{ version: 4, onApplied }}
      />
    </QueryClientProvider>
  )
  const confirm = await screen.findByRole("button", { name: "Run selection" })
  expect(confirm).toBeDisabled()
  expect(screen.getByText("Candidate A", { exact: false })).toBeVisible()
  await act(async () => {
    expect(ref.current?.submit("what is the difference")).toBe(true)
  })
  expect(
    await screen.findByRole("button", { name: "Retry shortlist request" })
  ).toBeVisible()
  expect(confirm).toBeVisible()
  await act(async () => {
    expect(ref.current?.submit("retry")).toBe(true)
  })
  expect(await screen.findByText(/waitlist holds alternates/)).toBeVisible()
  expect(
    vi.mocked(interpretShortlistRequest).mock.calls.map((call) => call[2])
  ).toEqual(["what is the difference", "what is the difference"])
  expect(confirm).toBeVisible()
  act(() => {
    expect(ref.current?.submit("choose @candidate-b")).toBe(true)
  })
  expect(confirm).toBeDisabled()
  act(() => {
    expect(ref.current?.submit("choose @candidate-c")).toBe(true)
  })
  expect(confirm).toBeEnabled()
  act(() => {
    expect(ref.current?.submit("confirm selection")).toBe(true)
  })
  await waitFor(() => expect(onApplied).toHaveBeenCalledOnce())
  expect(applySelection).toHaveBeenCalledWith(
    "list",
    policy,
    expect.any(String),
    "tie-digest",
    undefined,
    {
      tie_choices: ["b"],
      delegate_tie: false,
      waitlist_tie_choices: ["c"],
      delegate_waitlist_tie: false,
    }
  )
})

it("keeps earlier replies and lets the user review the last accepted criteria after a failed edit", async () => {
  const accepted = {
    outcome: "match" as const,
    assignment_type: null,
    skill_id: "coding",
    skill_name: "Coding",
    min_hours: "20",
    max_hours: null,
    method: "ranked" as const,
    capacity: 3,
    question: null,
    hours_to_clarify: null,
    skill_options: [],
  }
  const failedEdit = "I couldn't match that Organization / Institution."
  vi.mocked(interpretShortlistRequest)
    .mockReset()
    .mockResolvedValueOnce(accepted)
    .mockResolvedValueOnce({ ...accepted, min_hours: "25" })
    .mockResolvedValueOnce({
      ...accepted,
      outcome: "clarify",
      question: failedEdit,
    })
  vi.mocked(previewSelection)
    .mockReset()
    .mockResolvedValue({
      digest: "digest",
      eligible_count: 3,
      selected_count: 3,
      criteria_labels: { skill_id: "Coding", min_hours: "25" },
    })
  vi.mocked(applySelection).mockClear()
  const chatRef = createRef<ShortlistChatHandle>()
  render(
    <QueryClientProvider client={new QueryClient()}>
      <VimoShortlistSearch
        pathname="/shortlist"
        id="list"
        kind="volunteer"
        selection={{ version: 1, onApplied: vi.fn() }}
        embedded
        chatRef={chatRef}
      />
    </QueryClientProvider>
  )
  for (const prompt of [
    "Draw three volunteers with Coding and at least 20 hours",
    "Raise the minimum to 25 hours",
    "Only from this college",
  ]) {
    await act(async () => {
      expect(chatRef.current?.submit(prompt)).toBe(true)
    })
  }
  const transcript = screen.getByRole("log", { name: "Shortlist conversation" })
  const firstReply = within(transcript).getByText("20", { exact: true })
  const secondReply = within(transcript).getByText("25", { exact: true })
  expect(firstReply.compareDocumentPosition(secondReply)).toBe(
    Node.DOCUMENT_POSITION_FOLLOWING
  )
  const user = userEvent.setup()
  await user.click(
    screen.getByRole("button", { name: "Review current criteria" })
  )
  expect(screen.getByText(failedEdit)).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Preview selection" }))
  await waitFor(() =>
    expect(previewSelection).toHaveBeenCalledWith(
      "list",
      expect.objectContaining({
        criteria: { skill_id: "coding", min_hours: "25" },
        method: "ranked",
        capacity: 3,
      })
    )
  )
  expect(applySelection).not.toHaveBeenCalled()
})

it("clarifies, previews, selects, and downloads the PDF while chat stays open", async () => {
  const original = "Pick two volunteers with first aid and 20 hours"
  const onApplied = vi.fn()
  const onClose = vi.fn()
  const onApply = vi.fn()
  const base = {
    assignment_type: null,
    skill_id: null,
    skill_name: null,
    min_hours: null,
    max_hours: null,
    method: null,
    capacity: null,
    question: null,
    hours_to_clarify: null,
    skill_options: [],
  }
  vi.mocked(interpretShortlistRequest)
    .mockResolvedValueOnce({
      ...base,
      outcome: "clarify",
      question: "How should I apply 20 verified hours?",
      hours_to_clarify: "20",
    })
    .mockResolvedValueOnce({
      ...base,
      outcome: "match",
      skill_id: "skill",
      skill_name: "First Aid",
      min_hours: "20",
      method: "ranked",
      capacity: 2,
      additional_criteria: { qualification_id: "qualification" },
      additional_labels: { qualification_id: "Diploma" },
    })
  const run = {
    id: "run",
    method: "ranked" as const,
    eligible_count: 3,
    selected_count: 2,
    capacity: 2,
    applied_at: "2026-11-29T12:00:00Z",
  }
  vi.mocked(previewSelection).mockResolvedValue({
    digest: "digest",
    eligible_count: 3,
    selected_count: 2,
    criteria_labels: {
      skill_id: "First Aid",
      min_hours: "20",
      qualification_id: "Diploma",
    },
  })
  vi.mocked(applySelection).mockResolvedValue(run)
  vi.mocked(listSelectionResults).mockImplementation(async (_id, group) => ({
    success: true,
    message: null,
    data:
      group === "selected"
        ? [{ name: "Selected volunteer", username: "selected", position: 1 }]
        : [
            {
              name: "Waitlisted volunteer",
              username: "waitlisted",
              position: 3,
            },
          ],
    meta: {
      page: 1,
      page_size: 10,
      total_pages: 1,
      total_items: 1,
      has_next: false,
      has_previous: false,
    },
  }))
  vi.mocked(downloadSelectionReport).mockResolvedValue(
    new Blob(["pdf"], { type: "application/pdf" })
  )
  const created = vi.fn(() => "blob:test-report")
  vi.stubGlobal(
    "URL",
    Object.assign(class extends URL {}, {
      createObjectURL: created,
      revokeObjectURL: vi.fn(),
    })
  )
  const click = vi
    .spyOn(HTMLAnchorElement.prototype, "click")
    .mockImplementation(() => {})
  try {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <VimoShortlistSearch
          pathname="/shortlist"
          id="list"
          kind="volunteer"
          onApply={onApply}
          selection={{ version: 5, onApplied }}
          onChat={vi.fn()}
          onClose={onClose}
        />
      </QueryClientProvider>
    )
    const user = userEvent.setup()
    await user.type(
      screen.getByRole("textbox", { name: "Shortlist criteria" }),
      original
    )
    await user.click(screen.getByRole("button", { name: "Send" }))
    await user.click(
      await screen.findByRole("button", { name: "At least 20 hours" })
    )
    expect(interpretShortlistRequest).toHaveBeenLastCalledWith(
      "list",
      "volunteer",
      original,
      expect.any(AbortSignal),
      { hours_bound: "minimum" }
    )
    expect(await screen.findByText("First Aid")).toBeVisible()
    expect(screen.getByText("Diploma")).toBeVisible()
    expect(onApply).not.toHaveBeenCalled()
    expect(applySelection).not.toHaveBeenCalled()
    await user.click(screen.getByRole("button", { name: "Review selection" }))
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument()
    expect(screen.queryByLabelText("Number of places")).not.toBeInTheDocument()

    expect(
      await screen.findByText("3 eligible, 2 selected, 1 waitlisted")
    ).toBeVisible()
    expect(applySelection).not.toHaveBeenCalled()
    await user.click(screen.getByRole("button", { name: "Run selection" }))
    expect(await screen.findByText("Selection saved")).toBeVisible()
    expect(applySelection).toHaveBeenCalledWith(
      "list",
      {
        version: 5,
        method: "ranked",
        capacity: 2,
        criteria: {
          skill_id: "skill",
          min_hours: "20",
          qualification_id: "qualification",
        },
        rationale: "",
        ranking: [],
      },
      expect.any(String),
      "digest",
      undefined,
      undefined
    )
    expect(onApplied).toHaveBeenCalledWith(run)
    expect(onClose).not.toHaveBeenCalled()
    expect(await screen.findByText("Selected volunteer")).toBeVisible()
    await user.click(screen.getByRole("tab", { name: "Waitlist" }))
    expect(await screen.findByText("Waitlisted volunteer")).toBeVisible()
    await user.click(
      screen.getByRole("button", { name: "Download selection PDF" })
    )
    await waitFor(() => expect(click).toHaveBeenCalledOnce())
    expect(downloadSelectionReport).toHaveBeenCalledWith("list", "run")
    expect(created).toHaveBeenCalledOnce()
  } finally {
    click.mockRestore()
    vi.unstubAllGlobals()
  }
})
