import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { beforeEach, expect, it, vi } from "vitest"
import { ProgrammeDocumentsPage } from "./programme-documents-page"

const state = vi.hoisted(() => ({ query: "" }))

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(state.query),
}))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({
    isPending: false,
    data: { id: "person", role_codes: ["DZONGKHAG_COORDINATOR"] },
  }),
}))
vi.mock("@/features/permissions/hooks/use-permissions", () => ({
  usePermissions: () => ({ isLoading: false, can: () => true }),
}))
vi.mock("@/lib/api/authenticated-request", async (original) => ({
  ...(await original<object>()),
  authenticatedApiRequest: vi.fn(() => new Promise(() => {})),
}))

beforeEach(() => {
  state.query = ""
})

function open() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ProgrammeDocumentsPage />
    </QueryClientProvider>
  )
}

it("opens the inbox a notification links to", () => {
  state.query = "view=district"
  open()
  expect(screen.getByRole("tab", { name: "Cluster inbox" })).toHaveAttribute(
    "aria-selected",
    "true"
  )
})

it("ignores an inbox the person cannot open", () => {
  state.query = "view=admin"
  open()
  expect(
    screen.queryByRole("tab", { name: "Administrator inbox" })
  ).not.toBeInTheDocument()
  expect(screen.getAllByRole("tab")[0]).toHaveAttribute("aria-selected", "true")
})
