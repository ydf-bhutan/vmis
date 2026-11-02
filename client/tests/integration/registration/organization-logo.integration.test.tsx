import { useState } from "react"
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it } from "vitest"
import { OrganizationLogoUpload } from "@/features/organizations/components/organization-logo"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

let creates = 0,
  fail = false
function Harness() {
  const [id, setId] = useState("")
  return (
    <>
      <OrganizationLogoUpload value={id} onChange={setId} />
      <p data-testid="logo-id">{id}</p>
    </>
  )
}
beforeEach(() => {
  creates = 0
  fail = false
  setAccessToken("synthetic-logo-token")
  server.use(
    http.get("https://api.vmis.test/api/v1/auth/me", () =>
      HttpResponse.json({
        data: {
          id: "logo-owner",
          permissions: ["profile.read", "files.upload"],
        },
      })
    ),
    http.post(
      "https://api.vmis.test/api/v1/files/uploads",
      async ({ request }) => {
        creates++
        expect(await request.json()).toMatchObject({
          purpose: "ORGANIZATION_LOGO",
          content_type: "image/png",
        })
        return HttpResponse.json({
          data: {
            upload_session_id: "session",
            upload_type: "SINGLE",
            upload_url: "https://storage.vmis.test/logo",
            required_headers: { "Content-Type": "image/png" },
          },
        })
      }
    ),
    http.put("https://storage.vmis.test/logo", ({ request }) => {
      expect(request.headers.has("Authorization")).toBe(false)
      return new HttpResponse(null, { status: 200 })
    }),
    http.post(
      "https://api.vmis.test/api/v1/files/uploads/session/complete",
      () =>
        fail
          ? HttpResponse.json(
              { detail: "Image dimensions exceed logo limit" },
              { status: 422 }
            )
          : HttpResponse.json({ data: { id: "logo-file", status: "READY" } })
    ),
    http.post("https://api.vmis.test/api/v1/files/logo-file/download-url", () =>
      HttpResponse.json({
        data: {
          download_url: "https://storage.vmis.test/verified-logo",
          file_id: "logo-file",
        },
      })
    )
  )
})
describe("organization logo upload", () => {
  it("rejects oversized and unsafe formats before uploading", async () => {
    const user = userEvent.setup({ applyAccept: false })
    renderWithProviders(<Harness />)
    const input = screen.getByLabelText(
      "Organization / Institution logo (optional)"
    )
    await user.upload(
      input,
      new File(["svg"], "logo.svg", { type: "image/svg+xml" })
    )
    expect(await screen.findByRole("alert")).toHaveTextContent("JPEG or PNG")
    await user.upload(
      input,
      new File([new Uint8Array(2 * 1024 * 1024 + 1)], "logo.png", {
        type: "image/png",
      })
    )
    expect(screen.getByRole("alert")).toHaveTextContent("2 MB")
    expect(creates).toBe(0)
  })
  it("keeps server validation failures visible and supports retry/removal", async () => {
    const user = userEvent.setup()
    renderWithProviders(<Harness />)
    const input = screen.getByLabelText(
      "Organization / Institution logo (optional)"
    )
    fail = true
    await user.upload(
      input,
      new File(["png"], "logo.png", { type: "image/png" })
    )
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Image dimensions"
    )
    expect(screen.getByTestId("logo-id")).toBeEmptyDOMElement()
    fail = false
    await user.upload(
      input,
      new File(["png2"], "logo.png", { type: "image/png" })
    )
    await waitFor(() =>
      expect(screen.getByTestId("logo-id")).toHaveTextContent("logo-file")
    )
    await user.click(screen.getByRole("button", { name: "Remove logo" }))
    expect(screen.getByTestId("logo-id")).toBeEmptyDOMElement()
  })
})
