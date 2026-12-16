import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { beforeEach, expect, it, vi } from "vitest"
import { ShortlistDetailsPage } from "./shortlist-details-page"

const state = vi.hoisted(() => ({
  list: vi.fn(),
  change: vi.fn(),
  removeList: vi.fn(),
  loadingCountries: false,
  setOpenAssistant: vi.fn(),
  setShortlistContext: vi.fn(),
}))
vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard/volunteers/shortlists/list",
  useRouter: () => ({ push: vi.fn() }),
}))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "owner" } }),
}))
vi.mock("@/features/permissions/hooks/use-permissions", () => ({
  usePermissions: () => ({
    can: (p: string | string[]) =>
      Array.isArray(p) || p === "volunteers.read_all",
  }),
}))
vi.mock("@/features/assistant/components/assistant-session", () => ({
  useAssistantSession: () => ({ setOpenAssistant: state.setOpenAssistant, setShortlistContext: state.setShortlistContext }),
}))
vi.mock("@/features/portfolios/components/qualification-picker", () => ({
  QualificationPicker: ({
    onChange,
  }: {
    onChange: (id: string, name: string) => void
  }) => (
    <button onClick={() => onChange("qualification-1", "Diploma")}>
      Choose qualification
    </button>
  ),
}))
vi.mock("@/features/management/components/management-selectors", () => ({
  OrganizationChoice: ({ onChange }: { onChange: (value: object) => void }) => (
    <button onClick={() => onChange({ id: "org-1", name: "School" })}>
      Choose organization
    </button>
  ),
}))
vi.mock("@/features/volunteers/components/volunteer-location-choice", () => ({
  VolunteerLocationChoice: ({
    onChange,
  }: {
    onChange: (value: object) => void
  }) => (
    <button onClick={() => onChange({ id: "area-1" })}>Choose location</button>
  ),
}))
vi.mock("@/features/locations/hooks/use-public-locations", () => ({
  useCountryOptions: () => ({
    data: state.loadingCountries
      ? undefined
      : [{ id: "country-1", name: "Bhutan", is_bhutan: true }],
    isPending: state.loadingCountries,
    isError: false,
    refetch: vi.fn(),
  }),
}))
vi.mock("../api/shortlists-api", () => ({
  getShortlist: async () => ({
    id: "list",
    name: "Event",
    status: "ACTIVE",
    version: 1,
    volunteer_count: 0,
  }),
  listCandidates: (...args: unknown[]) => state.list(...args),
  changeMembers: (...args: unknown[]) => state.change(...args),
  deleteShortlist: (...args: unknown[]) => state.removeList(...args),
  setShortlistStatus: vi.fn(),
}))

beforeEach(() => {
  state.list.mockReset()
  state.change.mockReset().mockResolvedValue({})
  state.removeList.mockReset().mockResolvedValue(undefined)
  state.loadingCountries = false
  state.setOpenAssistant.mockReset()
  state.setShortlistContext.mockReset()
  state.list.mockResolvedValue({
    data: [
      {
        user_id: "person",
        username: "user",
        name: "Person",
        location: null,
        shortlisted: false,
      },
      {
        user_id: "member",
        username: "member",
        name: "Member",
        location: null,
        shortlisted: true,
      },
    ],
    meta: { page: 1, page_size: 20, total_pages: 1, total_items: 1 },
  })
})

it("opens the shared Vimo sheet without changing table filters", async () => {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <ShortlistDetailsPage id="list" />
    </QueryClientProvider>
  )
  await screen.findAllByRole("checkbox", { name: "Shortlist Person" })
  fireEvent.click(screen.getByRole("button", { name: "More filters" }))
  fireEvent.click(screen.getByRole("button", { name: "Choose qualification" }))
  await waitFor(() => {
    const params = state.list.mock.lastCall?.[1] as URLSearchParams
    expect(params.get("qualification_id")).toBe("qualification-1")
  })
  fireEvent.click(screen.getByRole("button", { name: "Find with Vimo" }))
  expect(state.setOpenAssistant).toHaveBeenCalledWith(true)
  expect(state.setShortlistContext).toHaveBeenCalledWith("list")
  const params = state.list.mock.lastCall?.[1] as URLSearchParams
  expect(params.get("view")).toBe("all")
  expect(params.get("country_id")).toBe("country-1")
  expect(params.get("qualification_id")).toBe("qualification-1")
})

it("applies and clears location and organization filters", async () => {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <ShortlistDetailsPage id="list" />
    </QueryClientProvider>
  )
  await screen.findAllByRole("checkbox", { name: "Shortlist Person" })
  expect(
    (state.list.mock.calls[0][1] as URLSearchParams).get("country_id")
  ).toBe("country-1")
  fireEvent.click(screen.getByRole("button", { name: "More filters" }))
  expect(screen.getByText("Bhutan")).toBeInTheDocument()
  fireEvent.click(screen.getByRole("button", { name: "Choose location" }))
  fireEvent.click(screen.getByRole("button", { name: "Choose organization" }))
  fireEvent.click(screen.getByRole("button", { name: "Choose qualification" }))
  fireEvent.change(screen.getByRole("spinbutton", { name: "Minimum age" }), {
    target: { value: "18" },
  })
  fireEvent.change(screen.getByRole("spinbutton", { name: "Maximum age" }), {
    target: { value: "30" },
  })
  await waitFor(() => {
    const params = state.list.mock.lastCall?.[1] as URLSearchParams
    expect(params.get("country_id")).toBe("country-1")
    expect(params.get("location_id")).toBe("area-1")
    expect(params.get("organization_id")).toBe("org-1")
    expect(params.get("qualification_id")).toBe("qualification-1")
    expect(params.get("min_age")).toBe("18")
    expect(params.get("max_age")).toBe("30")
    expect(params.get("page")).toBe("1")
  })
  fireEvent.click(screen.getByRole("button", { name: "Clear filters" }))
  await waitFor(() => {
    const params = state.list.mock.lastCall?.[1] as URLSearchParams
    expect(params.has("country_id")).toBe(false)
    expect(params.has("location_id")).toBe(false)
    expect(params.has("organization_id")).toBe(false)
    expect(params.has("qualification_id")).toBe(false)
    expect(params.has("min_age")).toBe(false)
    expect(params.has("max_age")).toBe(false)
  })
})

it("shows saved membership and confirms removal before changing it", async () => {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <ShortlistDetailsPage id="list" />
    </QueryClientProvider>
  )
  const member = (
    await screen.findAllByRole("checkbox", { name: "Shortlist Member" })
  )[0]
  expect(member).toBeChecked()
  expect(
    screen.getAllByRole("checkbox", { name: "Shortlist Person" })[0]
  ).not.toBeChecked()
  expect(
    screen.getAllByRole("checkbox", {
      name: "Shortlist volunteers on this page",
    })[0]
  ).toHaveAttribute("aria-checked", "mixed")
  fireEvent.click(member)
  expect(await screen.findByRole("alertdialog")).toBeInTheDocument()
  expect(state.change).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }))
  expect(member).toBeChecked()
  fireEvent.click(member)
  fireEvent.click(await screen.findByRole("button", { name: "Remove" }))
  await waitFor(() =>
    expect(state.change).toHaveBeenCalledWith(
      "list",
      1,
      ["member"],
      "remove",
      "volunteer"
    )
  )
})

it("waits for countries before requesting Bhutan candidates", async () => {
  state.loadingCountries = true
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  const page = () => (
    <QueryClientProvider client={client}>
      <ShortlistDetailsPage id="list" />
    </QueryClientProvider>
  )
  const { rerender } = render(page())
  await screen.findByText("Event")
  expect(state.list).not.toHaveBeenCalled()
  state.loadingCountries = false
  rerender(page())
  await waitFor(() => expect(state.list).toHaveBeenCalled())
  expect(
    (state.list.mock.calls[0][1] as URLSearchParams).get("country_id")
  ).toBe("country-1")
})

it("requires confirmation before deleting the shortlist", async () => {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  const user = userEvent.setup()
  render(
    <QueryClientProvider client={client}>
      <ShortlistDetailsPage id="list" />
    </QueryClientProvider>
  )
  await screen.findByText("Event")
  await user.click(screen.getByRole("button", { name: /Other actions/ }))
  await user.click(
    await screen.findByRole("menuitem", { name: "Delete shortlist" })
  )
  const dialog = await screen.findByRole("alertdialog")
  expect(within(dialog).getByText(/cannot be undone/i)).toBeInTheDocument()
  expect(state.removeList).not.toHaveBeenCalled()
  await user.click(
    within(dialog).getByRole("button", { name: "Delete shortlist" })
  )
  await waitFor(() =>
    expect(state.removeList).toHaveBeenCalledWith("list", 1, "volunteer")
  )
})

it("adds only remaining people when the mixed page checkbox is checked", async () => {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <ShortlistDetailsPage id="list" />
    </QueryClientProvider>
  )
  const boxes = await screen.findAllByRole("checkbox", {
    name: "Shortlist volunteers on this page",
  })
  fireEvent.click(boxes[0])
  await waitFor(() =>
    expect(state.change).toHaveBeenCalledWith(
      "list",
      1,
      ["person"],
      "add",
      "volunteer"
    )
  )
})

it("refreshes membership from the server after checking a person", async () => {
  let saved = false
  state.list.mockImplementation(async () => ({
    data: [
      {
        user_id: "person",
        username: "user",
        name: "Person",
        location: null,
        shortlisted: saved,
      },
    ],
    meta: { page: 1, page_size: 20, total_pages: 1, total_items: 1 },
  }))
  state.change.mockImplementation(async () => {
    saved = true
    return {}
  })
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <ShortlistDetailsPage id="list" />
    </QueryClientProvider>
  )
  const box = (
    await screen.findAllByRole("checkbox", { name: "Shortlist Person" })
  )[0]
  expect(box).not.toBeChecked()
  fireEvent.click(box)
  await waitFor(() =>
    expect(
      screen.getAllByRole("checkbox", { name: "Shortlist Person" })[0]
    ).toBeChecked()
  )
  expect(state.list.mock.calls.length).toBeGreaterThan(1)
})
