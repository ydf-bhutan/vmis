import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { expect, it, vi } from "vitest"
import { VolunteerShortlists } from "./shortlisting-page"

const state = vi.hoisted(() => ({ remove: vi.fn(), status: "ACTIVE" }))
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "owner" } }),
}))
vi.mock("../api/shortlists-api", () => ({
  listShortlists: async () => ({
    data: [
      {
        id: "one",
        name: "Outreach",
        status: state.status,
        purpose: "",
        volunteer_count: 1,
        version: 3,
        updated_at: "2026-01-01T00:00:00Z",
      },
    ],
    meta: { page: 1, total_pages: 1, total_items: 1 },
  }),
  deleteShortlist: (...args: unknown[]) => state.remove(...args),
}))

it.each(["ACTIVE", "ARCHIVED"])(
  "allows deleting a %s shortlist from the list after confirmation",
  async (status) => {
    state.status = status
    state.remove.mockReset().mockResolvedValue(undefined)
    const user = userEvent.setup()
    const client = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
        mutations: { retry: false },
      },
    })
    render(
      <QueryClientProvider client={client}>
        <VolunteerShortlists />
      </QueryClientProvider>
    )
    await user.click(
      (
        await screen.findAllByRole("button", { name: "Actions for Outreach" })
      )[0]
    )
    await user.click(
      await screen.findByRole("menuitem", { name: "Delete shortlist" })
    )
    const dialog = await screen.findByRole("alertdialog")
    expect(state.remove).not.toHaveBeenCalled()
    await user.click(
      within(dialog).getByRole("button", { name: "Delete shortlist" })
    )
    await waitFor(() =>
      expect(state.remove).toHaveBeenCalledWith("one", 3, "volunteer")
    )
  }
)
