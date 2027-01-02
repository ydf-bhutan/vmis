import { screen } from "@testing-library/react"
import { delay } from "msw"
import { http, HttpResponse } from "msw/http"
import { beforeEach, expect, it } from "vitest"

import { setAccessToken } from "@/features/auth/lib/access-token"
import { ProfileServiceHours } from "@/features/service-hours/components/profile-service-hours"
import { useShowsServiceProgress } from "@/features/service-hours/hooks"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

const origin = "https://api.vmis.test/api/v1"
const nothing = {
  can_earn: false,
  verified_hours: 0,
  coordinator_hours: 0,
  combined_hours: 0,
  pending_hours: 0,
  badges: [],
  milestones: [],
  journey: [],
  entries: [],
}

function respond(hours: object, role = "ADMIN", account: object = {}) {
  server.use(
    http.get(`${origin}/auth/me`, () =>
      HttpResponse.json({
        data: {
          id: "person",
          username: "person",
          email: "person@example.com",
          status: "ACTIVE",
          role_codes: [role],
          permissions: ["hours.read"],
          ...account,
        },
      })
    ),
    http.get(`${origin}/me/service-hours`, () =>
      HttpResponse.json({ data: hours })
    ),
    http.get(`${origin}/me/service-hours/contributions`, () =>
      HttpResponse.json({ data: { items: [], has_next: false } })
    )
  )
}

function Page() {
  return (
    <>
      <p>{useShowsServiceProgress() ? "Link shown" : "Link hidden"}</p>
      <ProfileServiceHours fullPage />
    </>
  )
}

beforeEach(() => setAccessToken("synthetic-access"))

it("explains why an administrator has no service progress", async () => {
  respond(nothing)
  renderWithProviders(<Page />)
  expect(
    await screen.findByText(/^Administrators don't earn service hours/)
  ).toBeVisible()
  expect(screen.getByText("Link hidden")).toBeVisible()
  expect(screen.queryByText("Volunteer activity history")).toBeNull()
})

it("keeps what an administrator earned as a volunteer", async () => {
  respond({ ...nothing, verified_hours: 5, combined_hours: 5 })
  renderWithProviders(<Page />)
  expect(await screen.findByText(/before you became an/)).toBeVisible()
  expect(await screen.findByText("Link shown")).toBeVisible()
  expect(screen.getByText("Volunteer activity history")).toBeVisible()
})

it("shows the link without waiting for the hours to load", async () => {
  respond({}, "ADMIN", { earns_service_hours: true })
  server.use(
    http.get(`${origin}/me/service-hours`, async () => {
      await delay("infinite")
      return HttpResponse.json({ data: nothing })
    })
  )
  renderWithProviders(<Page />)
  expect(await screen.findByText("Link shown")).toBeVisible()
})

it("shows volunteers their progress before they have any hours", async () => {
  respond({ ...nothing, can_earn: true }, "VOLUNTEER")
  renderWithProviders(<Page />)
  expect(await screen.findByText("Volunteer activity history")).toBeVisible()
  expect(screen.getByText("Link shown")).toBeVisible()
  expect(screen.queryByText(/Administrators don't earn/)).toBeNull()
})
