import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { expect, it } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { EventCertificateRequests } from "@/features/events/components/event-details/event-certificate-requests"
import { server } from "@/tests/mocks/server"
import { renderWithProviders } from "@/tests/render"

it("directs an authorized reviewer to the queue when they cannot request certificates for the event", async () => {
  setAccessToken("synthetic-access")
  server.use(
    http.get(
      "https://api.vmis.test/api/v1/events/event-1/certificate-requests",
      () => HttpResponse.json({ detail: "Event not found" }, { status: 404 })
    )
  )
  renderWithProviders(
    <EventCertificateRequests eventId="event-1" userId="reviewer" canReview />
  )

  expect(
    await screen.findByRole("link", { name: "Review certificate requests" })
  ).toHaveAttribute("href", "/dashboard/certificate-requests")
  expect(
    screen.queryByRole("button", { name: "Request certificates" })
  ).toBeNull()
})

it("confirms a reviewed recipient set and starts direct issuance", async () => {
  setAccessToken("synthetic-access")
  const path =
    "https://api.vmis.test/api/v1/events/event-1/certificate-requests"
  const version = "a".repeat(64)
  const rationale = "Recognize verified volunteer service."
  let submission: unknown
  server.use(
    http.get(path, () =>
      HttpResponse.json({
        data: {
          can_request: !submission,
          direct_issue_recipient_version: submission ? null : version,
          eligible_recipient_count: submission ? 0 : 3,
          legacy_certificate_count: 0,
          history: submission
            ? [
                {
                  status: "ISSUING",
                  issued_directly: true,
                  requester_name: "Test Administrator",
                  requested_at: "2026-12-18T01:00:00Z",
                  approved_recipient_count: 3,
                  issued_recipient_count: 0,
                  rationale,
                },
              ]
            : [],
        },
      })
    ),
    http.post(`${path}/issue`, async ({ request }) => {
      submission = await request.json()
      return HttpResponse.json({ data: { status: "ISSUING" } })
    })
  )
  const user = userEvent.setup()
  renderWithProviders(
    <EventCertificateRequests eventId="event-1" userId="issuer" />
  )

  await user.click(
    await screen.findByRole("button", { name: "Issue certificates" })
  )
  expect(
    screen.getByText(/generating certificates for 3 eligible participants/)
  ).toBeVisible()
  expect(
    screen.queryByRole("button", { name: "Request certificates" })
  ).toBeNull()
  await user.type(
    screen.getByRole("textbox", { name: "Reason for issuing *" }),
    rationale
  )
  await user.click(screen.getByRole("button", { name: "Issue certificates" }))

  expect(
    await screen.findByText(/Authorized directly by Test Administrator/)
  ).toBeVisible()
  expect(submission).toEqual({ rationale, recipient_version: version })
})
