import { act, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, expect, it, vi } from "vitest"
import { AppearanceSettings } from "@/features/appearance/components/appearance-settings"
import { AppearanceSync } from "@/features/appearance/components/appearance-sync"
import {
  appearanceScript,
  defaultAppearance,
  paintAppearance,
  rememberAppearance,
  type Appearance,
} from "@/features/appearance/lib/appearance"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ pathname: "/dashboard/settings" }))
vi.mock("next/navigation", () => ({ usePathname: () => navigation.pathname }))

const origin = "https://api.vmis.test/api/v1"
const dark: Appearance = {
  theme: "dark",
  text_size: "large",
  reduce_motion: true,
  seasonal_effects: false,
  season: "auto",
}
const root = document.documentElement
let deviceDark = false
let deviceChanged: (() => void) | undefined

function account(appearance: Appearance | null) {
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({ data: { id: "me", permissions: [], appearance } })
    )
  )
}
function page() {
  return renderWithProviders(
    <>
      <AppearanceSync />
      <AppearanceSettings />
    </>
  )
}

beforeEach(() => {
  setAccessToken("synthetic-access")
  navigation.pathname = "/dashboard/settings"
  deviceDark = false
  rememberAppearance(null)
  paintAppearance(null)
  vi.stubGlobal("matchMedia", () => ({
    matches: deviceDark,
    addEventListener: (_: string, listener: () => void) => {
      deviceChanged = listener
    },
    removeEventListener: () => {},
  }))
})

it("applies a choice at once and saves the full set to the account", async () => {
  account(null)
  const bodies: unknown[] = []
  server.use(
    http.put(`${origin}/me/appearance`, async ({ request }) => {
      const body = await request.json()
      bodies.push(body)
      return HttpResponse.json({ data: body })
    })
  )
  const user = userEvent.setup()
  page()
  const option = screen.getByRole("radio", { name: "Dark" })
  await waitFor(() => expect(option).not.toHaveAttribute("data-disabled"))
  await user.click(option)
  expect(root).toHaveClass("dark")
  await user.click(screen.getByRole("radio", { name: "Extra large" }))
  expect(root).toHaveAttribute("data-text-size", "extra_large")
  await user.click(screen.getByRole("switch", { name: "Reduce motion" }))
  expect(root).toHaveAttribute("data-reduce-motion")
  await user.click(screen.getByRole("switch", { name: "Seasonal effects" }))
  await waitFor(() =>
    expect(bodies).toEqual([
      { ...defaultAppearance, theme: "dark" },
      { ...defaultAppearance, theme: "dark", text_size: "extra_large" },
      { ...dark, text_size: "extra_large" },
      { ...dark, text_size: "extra_large", seasonal_effects: true },
    ])
  )
  await user.click(screen.getByRole("button", { name: "Reset" }))
  expect(root).not.toHaveClass("dark")
  expect(root).toHaveAttribute("data-text-size", "default")
})

it("saves a picked season, and locks the choice while effects are off", async () => {
  account(null)
  const bodies: unknown[] = []
  server.use(
    http.put(`${origin}/me/appearance`, async ({ request }) => {
      const body = await request.json()
      bodies.push(body)
      return HttpResponse.json({ data: body })
    })
  )
  const user = userEvent.setup()
  page()
  const spring = screen.getByRole("radio", { name: "Spring" })
  const effects = screen.getByRole("switch", { name: "Seasonal effects" })
  await waitFor(() => expect(effects).not.toHaveAttribute("data-disabled"))
  expect(effects).not.toBeChecked()
  expect(spring).toHaveAttribute("data-disabled")
  await user.click(effects)
  expect(spring).not.toHaveAttribute("data-disabled")
  expect(screen.getByRole("radio", { name: "Match calendar" })).toBeChecked()
  await user.click(spring)
  expect(spring).toBeChecked()
  await waitFor(() =>
    expect(bodies).toEqual([
      { ...defaultAppearance, seasonal_effects: true },
      { ...defaultAppearance, seasonal_effects: true, season: "spring" },
    ])
  )
  await user.click(effects)
  expect(spring).toHaveAttribute("data-disabled")
  expect(spring).toBeChecked()
})

it("returns to the saved choice when saving fails", async () => {
  account({ ...dark, theme: "light" })
  server.use(
    http.put(`${origin}/me/appearance`, () =>
      HttpResponse.json({ detail: "Unavailable" }, { status: 503 })
    )
  )
  const user = userEvent.setup()
  page()
  await waitFor(() => expect(root).toHaveAttribute("data-text-size", "large"))
  await user.click(screen.getByRole("radio", { name: "Dark" }))
  await waitFor(() =>
    expect(screen.getByRole("radio", { name: "Light" })).toBeChecked()
  )
  expect(root).not.toHaveClass("dark")
})

it("replaces another account's look with this account's", async () => {
  rememberAppearance(dark)
  account(null)
  page()
  expect(root).toHaveClass("dark")
  await waitFor(() => expect(root).not.toHaveClass("dark"))
  expect(localStorage.getItem("vmis.appearance")).toBeNull()
})

it("follows the device theme while it is set to match", async () => {
  account({ ...dark, theme: "system" })
  page()
  await waitFor(() => expect(root).toHaveAttribute("data-text-size", "large"))
  expect(root).not.toHaveClass("dark")
  deviceDark = true
  act(() => deviceChanged?.())
  expect(root).toHaveClass("dark")
})

it("keeps public pages in their standard look", () => {
  rememberAppearance(dark)
  navigation.pathname = "/about-us"
  renderWithProviders(<AppearanceSync />)
  expect(root).not.toHaveClass("dark")
  expect(root).toHaveAttribute("data-text-size", "default")
})

it("paints the saved look before the app starts, only on the dashboard", () => {
  rememberAppearance(dark)
  const run = (pathname: string) =>
    new Function("location", appearanceScript)({ pathname })
  run("/about-us")
  expect(root).not.toHaveClass("dark")
  run("/dashboard/users")
  expect(root).toHaveClass("dark")
  expect(root).toHaveAttribute("data-text-size", "large")
})
