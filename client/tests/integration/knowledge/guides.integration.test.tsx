import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { GuideListPage } from "@/features/knowledge/pages/guide-list-page"
import { GuidePage } from "@/features/knowledge/pages/guide-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => "/dashboard/knowledge-base/guides",
}))

const guides = "https://api.vmis.test/api/v1/knowledge/guides"
const id = "account.change_password"
const original = "Open Security, then select Change password."

const guide = (changes = {}) => ({
  id,
  title: "Change your password",
  group: "ACCOUNT",
  state: "ORIGINAL",
  url: "/dashboard/settings/security",
  limited: false,
  updated_at: null,
  content: original,
  is_active: true,
  is_edited: false,
  has_update: false,
  original_title: "Change your password",
  original_content: original,
  updated_by_name: null,
  revision: 0,
  ...changes,
})
const edited = guide({
  state: "UPDATE_AVAILABLE",
  content: "Ask the office to change your password.",
  is_edited: true,
  has_update: true,
  updated_at: "2027-01-01T04:00:00Z",
  updated_by_name: "Demo Admin",
  revision: 3,
})

function signIn(permissions: string[]) {
  server.use(
    http.get("https://api.vmis.test/api/v1/auth/me", () =>
      HttpResponse.json({ data: { id: "user-1", permissions } })
    )
  )
}

const serve = (row: ReturnType<typeof guide>) =>
  server.use(
    http.get(`${guides}/${id}`, () => HttpResponse.json({ data: row }))
  )

beforeEach(() => {
  setAccessToken("synthetic-access")
  navigation.push.mockReset()
  signIn(["knowledge.read", "knowledge.manage"])
})

describe("Platform guides", () => {
  it("lists who each guide is for and its state, without internal names", async () => {
    server.use(
      http.get(guides, () =>
        HttpResponse.json({
          data: [
            edited,
            guide({
              id: "events.create",
              title: "Create an event",
              group: "ACTIVITIES",
              state: "OFF",
              limited: true,
            }),
          ],
          meta: {
            page: 1,
            page_size: 10,
            total_items: 2,
            total_pages: 1,
            has_next: false,
            has_previous: false,
          },
        })
      )
    )
    renderWithProviders(<GuideListPage />)
    const row = (
      await screen.findByRole("link", { name: "Create an event" })
    ).closest("tr")!
    expect(within(row).getByText("Switched off")).toBeInTheDocument()
    expect(
      within(row).getByText("People who can open the page")
    ).toBeInTheDocument()
    expect(screen.getByText("Newer text available")).toBeInTheDocument()
    expect(screen.queryByText("events.create")).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("tab", { name: "Documents" }))
    expect(navigation.push).toHaveBeenCalledWith("/dashboard/knowledge-base", {
      scroll: false,
    })
  })

  it("saves an edit with the revision that was opened, then the next one", async () => {
    let row = guide()
    const bodies: unknown[] = []
    server.use(
      http.get(`${guides}/${id}`, () => HttpResponse.json({ data: row })),
      http.put(`${guides}/${id}`, async ({ request }) => {
        const body = (await request.json()) as Record<string, unknown>
        bodies.push(body)
        row = guide({
          ...body,
          is_edited: true,
          state: "EDITED",
          revision: bodies.length,
        })
        return HttpResponse.json({ data: row })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<GuidePage guideId={id} />)
    await user.type(
      await screen.findByRole("textbox", { name: "Steps *" }),
      " Sign in again."
    )
    await user.click(screen.getByRole("button", { name: "Save Changes" }))
    expect(
      await screen.findByRole("heading", { name: "VMIS text" })
    ).toBeInTheDocument()
    expect(bodies[0]).toEqual({
      title: "Change your password",
      content: `${original} Sign in again.`,
      is_active: true,
      revision: 0,
    })
    await user.click(
      screen.getByRole("switch", { name: "Vimo uses this guide" })
    )
    await user.click(screen.getByRole("button", { name: "Save Changes" }))
    await waitFor(() =>
      expect(bodies[1]).toMatchObject({ is_active: false, revision: 1 })
    )
  })

  it("offers a newer VMIS text and asks before removing the edit", async () => {
    serve(edited)
    let restored: unknown
    server.use(
      http.post(`${guides}/${id}/restore`, async ({ request }) => {
        restored = await request.json()
        serve(guide({ revision: 4 }))
        return HttpResponse.json({ data: guide({ revision: 4 }) })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<GuidePage guideId={id} />)
    expect(
      await screen.findByText("VMIS has a newer text for this guide")
    ).toBeInTheDocument()
    expect(screen.getByText(original)).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Use the VMIS text" }))
    const dialog = await screen.findByRole("alertdialog")
    expect(restored).toBeUndefined()
    await user.click(
      within(dialog).getByRole("button", { name: "Use the VMIS text" })
    )
    await waitFor(() => expect(restored).toEqual({ revision: 3 }))
    await waitFor(() =>
      expect(screen.getByRole("textbox", { name: "Steps *" })).toHaveValue(
        original
      )
    )
  })

  it("is read only without the manage permission", async () => {
    signIn(["knowledge.read"])
    serve(edited)
    renderWithProviders(<GuidePage guideId={id} />)
    expect(
      await screen.findByRole("textbox", { name: "Steps *" })
    ).toBeDisabled()
    expect(
      screen.queryByRole("button", { name: "Use the VMIS text" })
    ).not.toBeInTheDocument()
  })
})
