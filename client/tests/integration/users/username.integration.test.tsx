import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { delay } from "msw"
import { beforeEach, expect, it, vi } from "vitest"
import { ProfileEditForm } from "@/features/account/components/profile-edit-form"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))

const base = "https://api.vmis.test/api/v1/me/account"
const onClose = vi.fn()
const data = {
  account: {
    id: "owner",
    username: "pema.current",
    email: "pema@example.com",
    first_name: "Pema",
    status: "ACTIVE" as const,
    permissions: ["profile.update"],
  },
}

beforeEach(() => {
  setAccessToken("synthetic-access")
  onClose.mockClear()
})

it("checks after typing stops, skips the current/invalid username and prevents saving an unavailable name", async () => {
  const calls: string[] = []
  let writes = 0
  server.use(
    http.post(`${base}/username-availability`, async ({ request }) => {
      const { username } = (await request.json()) as { username: string }
      calls.push(username)
      return HttpResponse.json({
        data: { username, available: username !== "already.used" },
      })
    }),
    http.patch(base, () => {
      writes++
      return HttpResponse.json({ data: {} })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<ProfileEditForm data={data} onClose={onClose} />)
  expect(screen.getByText("This is your current username.")).toBeVisible()
  expect(screen.getByRole("button", { name: "Save changes" })).toBeDisabled()
  const input = screen.getByLabelText("Username *")
  await user.clear(input)
  await user.type(input, "ab")
  expect(screen.getByText("Use at least 3 characters.")).toBeVisible()
  expect(calls).toHaveLength(0)
  await user.clear(input)
  await user.type(input, "Already.Used")
  expect(screen.getByText("Checking availability…")).toBeVisible()
  expect(
    await screen.findByText("This username is already in use. Try another.")
  ).toBeVisible()
  expect(calls).toEqual(["already.used"])
  expect(writes).toBe(0)
  expect(input).toHaveAttribute("aria-invalid", "true")
  await user.clear(input)
  await user.type(input, "pema.available")
  expect(await screen.findByText("This username is available.")).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Save changes" }))
  await waitFor(() => expect(onClose).toHaveBeenCalledOnce())
})

it("ignores a delayed check for an older value and handles a conflict when saving", async () => {
  server.use(
    http.post(`${base}/username-availability`, async ({ request }) => {
      const { username } = (await request.json()) as { username: string }
      if (username === "older.name") await delay(1000)
      return HttpResponse.json({
        data: { username, available: username === "older.name" },
      })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(<ProfileEditForm data={data} onClose={onClose} />)
  const input = screen.getByLabelText("Username *")
  await user.clear(input)
  await user.type(input, "older.name")
  await delay(450)
  await user.clear(input)
  await user.type(input, "newer.name")
  expect(
    await screen.findByText("This username is already in use. Try another.")
  ).toBeVisible()
  await delay(700)
  expect(
    screen.queryByText("This username is available.")
  ).not.toBeInTheDocument()
  expect(screen.getByRole("button", { name: "Save changes" })).toBeDisabled()
})

it("allows a definitive save after a check failure and shows a concurrent claim beside the field", async () => {
  server.use(
    http.post(`${base}/username-availability`, () =>
      HttpResponse.json({ detail: "Unavailable" }, { status: 503 })
    ),
    http.patch(base, () =>
      HttpResponse.json(
        {
          detail: {
            code: "USERNAME_TAKEN",
            message:
              "This username is already in use. Choose another username.",
          },
        },
        { status: 409 }
      )
    )
  )
  const user = userEvent.setup()
  renderWithProviders(<ProfileEditForm data={data} onClose={onClose} />)
  const input = screen.getByLabelText("Username *")
  await user.clear(input)
  await user.type(input, "claimed.name")
  expect(
    await screen.findByText(/We couldn’t check availability/)
  ).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Save changes" }))
  expect(
    await screen.findByText("This username is already in use. Try another.")
  ).toBeVisible()
  expect(onClose).not.toHaveBeenCalled()
  expect(input).toHaveValue("claimed.name")
})
