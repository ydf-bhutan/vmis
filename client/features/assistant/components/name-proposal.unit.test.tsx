import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { NameChangeProposal } from "./name-proposal"

vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiRequest: vi.fn(),
}))
const request = vi.mocked(authenticatedApiRequest)
const proposal = {
  proposal_id: "4cf41d5c-ffda-4b2b-a634-bac87083db88",
  username: "tashi",
  current_name: "Old Name",
  proposed_name: "New Name",
  expires_at: "2026-11-05T12:00:00Z",
}

beforeEach(() => {
  request.mockReset()
})

describe("name change review", () => {
  it("displays exact details and changes nothing until confirmation", async () => {
    const onDecision = vi.fn()
    request.mockResolvedValue({ data: { status: "applied" } } as never)
    render(
      <QueryClientProvider client={new QueryClient()}>
        <NameChangeProposal proposal={proposal} onDecision={onDecision} />
      </QueryClientProvider>
    )
    expect(screen.getByText("Account: tashi")).toBeVisible()
    expect(screen.getByText("Current name: Old Name")).toBeVisible()
    expect(screen.getByText("New name: New Name")).toBeVisible()
    expect(request).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole("button", { name: "Confirm name change" }))
    await waitFor(() =>
      expect(request).toHaveBeenCalledWith(
        `/api/v1/assistant/name-proposals/${proposal.proposal_id}/approve`,
        { method: "POST" }
      )
    )
    await waitFor(() => expect(onDecision).toHaveBeenCalledWith("applied"))
  })

  it("keeps an error visible when the request fails", async () => {
    request.mockRejectedValue(new Error("Permission denied"))
    render(
      <QueryClientProvider client={new QueryClient()}>
        <NameChangeProposal proposal={proposal} onDecision={vi.fn()} />
      </QueryClientProvider>
    )
    fireEvent.click(screen.getByRole("button", { name: "Reject" }))
    expect(await screen.findByRole("alert")).toBeVisible()
  })
})
