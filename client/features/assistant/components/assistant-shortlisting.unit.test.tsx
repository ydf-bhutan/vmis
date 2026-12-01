import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"
import type { Shortlist } from "@/features/volunteer-shortlisting/types"
import { AssistantShortlisting } from "./assistant-shortlisting"

const shortlists: Shortlist[] = ["Outreach", "Workshop"].map((name) => ({
  id: name,
  name,
  purpose: "",
  status: "ACTIVE",
  version: 1,
  volunteer_count: 0,
  created_at: "",
  updated_at: "",
}))

vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "owner" } }),
}))

vi.mock("@/features/volunteer-shortlisting/api/shortlists-api", () => ({
  createShortlist: async ({
    name,
    purpose,
  }: {
    name: string
    purpose: string
  }) => {
    const shortlist = { ...shortlists[0], id: name, name, purpose }
    shortlists.push(shortlist)
    return shortlist
  },
  getShortlist: async (id: string) => shortlists.find((list) => list.id === id),
  listShortlists: async () => ({
    data: shortlists,
    meta: { has_next: false },
  }),
}))

vi.mock("@/features/volunteer-shortlisting/components/find-with-vimo", () => ({
  VimoShortlistSearch: ({
    id,
    initialRequest,
  }: {
    id: string
    initialRequest?: string
  }) => (
    <p>
      Draft for {id}
      {initialRequest && `: ${initialRequest}`}
    </p>
  ),
}))

it("keeps the attached shortlist on cancel and allows switching or removing it from the composer", async () => {
  const host = document.createElement("div")
  host.setAttribute("aria-label", "Composer controls")
  document.body.append(host)
  const onDismiss = vi.fn()
  try {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <AssistantShortlisting
          initialShortlistId="Outreach"
          composerHost={host}
          busy={false}
          onDismiss={onDismiss}
        />
      </QueryClientProvider>
    )

    const user = userEvent.setup()
    const controls = within(host)
    await user.click(
      await controls.findByRole("button", {
        name: "Change shortlist: Outreach",
      })
    )
    const picker = screen.getByRole("dialog", { name: "Choose a shortlist" })
    await user.click(within(picker).getByRole("button", { name: "Cancel" }))
    expect(screen.getByText("Draft for Outreach")).toBeVisible()

    await user.click(
      controls.getByRole("button", { name: "Change shortlist: Outreach" })
    )
    await user.click(await screen.findByRole("button", { name: "Workshop" }))
    expect(await screen.findByText("Draft for Workshop")).toBeVisible()

    await user.click(
      controls.getByRole("button", { name: "Remove shortlist from chat" })
    )
    expect(onDismiss).toHaveBeenCalledOnce()
  } finally {
    host.remove()
  }
})

it("offers a dismiss action before a shortlist is chosen", async () => {
  const host = document.createElement("div")
  document.body.append(host)
  const onDismiss = vi.fn()
  try {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <AssistantShortlisting
          composerHost={host}
          busy={false}
          onDismiss={onDismiss}
        />
      </QueryClientProvider>
    )
    const user = userEvent.setup()
    await screen.findByRole("dialog", { name: "Choose a shortlist" })
    await user.click(screen.getByRole("button", { name: "Cancel" }))
    await user.click(
      within(host).getByRole("button", { name: "Dismiss shortlisting" })
    )
    expect(onDismiss).toHaveBeenCalledOnce()
  } finally {
    host.remove()
  }
})

it("hands the original request to the shortlist as soon as it is created", async () => {
  const host = document.createElement("div")
  document.body.append(host)
  const request =
    "Find volunteers from Gyalpozhing College of Information Technology."
  try {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <AssistantShortlisting
          composerHost={host}
          busy={false}
          initialRequest={request}
          onDismiss={vi.fn()}
        />
      </QueryClientProvider>
    )
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole("button", { name: "New shortlist" })
    )
    await user.type(
      screen.getByRole("textbox", { name: "Shortlist name" }),
      "Awards volunteers"
    )
    await user.click(screen.getByRole("button", { name: "Create shortlist" }))
    expect(
      await screen.findByText(`Draft for Awards volunteers: ${request}`)
    ).toBeVisible()
  } finally {
    host.remove()
  }
})
