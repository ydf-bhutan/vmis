import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { CertificateVerification } from "@/features/events/api/certificates-api"
import { sha256Hex } from "@/features/events/lib/certificate-fingerprint"
import { CertificateVerificationPage } from "@/features/events/pages/certificate-verification-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn() }))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => "/verify",
}))

const origin = "https://api.vmis.test"
const verifyUrl = `${origin}/api/v1/events/certificates/verify/:reference`
const pdf = new File(["%PDF-1.7 issued certificate"], "certificate.pdf", {
  type: "application/pdf",
})
const code = "YVIA-2026-7K3M-Q9TD"
let record: CertificateVerification
let requested: string[]
let pictures: string[]
const pictureUrl = `${verifyUrl}/preview`

beforeEach(async () => {
  navigation.replace.mockReset()
  requested = []
  pictures = []
  // The certificate frame scales to the width it is given.
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(
        private readonly callback: (
          entries: { contentRect: { width: number } }[]
        ) => void
      ) {}
      observe() {
        this.callback([{ contentRect: { width: 768 } }])
      }
      disconnect() {}
    }
  )
  record = {
    certificate_code: code,
    kind: "EVENT",
    recipient_name: "Karma Wangmo",
    title: "Certificate of Participation",
    event_title: "Clean Thimphu drive",
    badge_name: null,
    event_start: "2026-03-12T03:00:00Z",
    event_end: "2026-03-14T09:00:00Z",
    timezone_name: "Asia/Thimphu",
    verified_hours: "12.5",
    issuer: "Bhutan Youth Development Fund · Young Volunteers In Action",
    signatories: [{ name: "Sonam Dorji", title: "Programme Lead" }],
    issued_at: "2026-03-20T04:00:00Z",
    status: "VALID",
    signature_valid: true,
    revoked_at: null,
    pdf_sha256: await sha256Hex(pdf),
    signature_algorithm: "Ed25519",
    key_fingerprint: "a1b2c3d4e5f60718",
    checked_at: "2026-12-17T04:00:00Z",
  }
  server.use(
    http.get(verifyUrl, ({ params }) => {
      requested.push(String(params.reference))
      return [code, "6f1c2b9a-0d4e-4f7a-9b1c-2d3e4f5a6b7c"].includes(
        String(params.reference)
      )
        ? HttpResponse.json({ data: record })
        : HttpResponse.json(
            { detail: "Certificate not found" },
            { status: 404 }
          )
    }),
    http.get(pictureUrl, ({ params }) => {
      pictures.push(String(params.reference))
      return HttpResponse.json({
        data: { html: "<!doctype html><p>Karma Wangmo</p>" },
      })
    })
  )
})

describe("public certificate check", () => {
  it("shows a valid certificate's facts without private identifiers", async () => {
    renderWithProviders(
      <CertificateVerificationPage certificateId="yvia-2026-7k3m-q9td" />
    )
    expect(await screen.findByText("Valid certificate")).toBeVisible()
    expect(requested).toEqual([code])
    expect(screen.getByText("Karma Wangmo")).toBeVisible()
    expect(screen.getByText("Clean Thimphu drive")).toBeVisible()
    expect(screen.getByText("12 March 2026 – 14 March 2026")).toBeVisible()
    expect(screen.getByText("12.5 verified hours")).toBeVisible()
    expect(screen.getByText("Sonam Dorji, Programme Lead")).toBeVisible()
    expect(document.body.textContent).not.toMatch(/VOL-|CID/)
    expect(navigation.replace).not.toHaveBeenCalled()
  })

  it("shows the certificate drawn from the signed record, sandboxed", async () => {
    renderWithProviders(<CertificateVerificationPage certificateId={code} />)
    const frame = await screen.findByTitle(`Certificate ${code}`)
    expect(frame).toHaveAttribute("sandbox", "")
    expect(frame.getAttribute("srcdoc")).toContain("Karma Wangmo")
    expect(pictures).toEqual([code])
    expect(
      screen.getByText(/Signatures are not shown on this page/)
    ).toBeVisible()
  })

  it("keeps the details when an older certificate has no picture", async () => {
    server.use(
      http.get(pictureUrl, () =>
        HttpResponse.json({ detail: "No picture" }, { status: 404 })
      )
    )
    renderWithProviders(<CertificateVerificationPage certificateId={code} />)
    expect(await screen.findByText("Valid certificate")).toBeVisible()
    await waitFor(() =>
      expect(screen.queryByText(/Drawn from our signed record/)).toBeNull()
    )
    expect(screen.getByText("Karma Wangmo")).toBeVisible()
  })

  it("moves older links to the readable certificate ID", async () => {
    renderWithProviders(
      <CertificateVerificationPage certificateId="6f1c2b9a-0d4e-4f7a-9b1c-2d3e4f5a6b7c" />
    )
    expect(await screen.findByText("Valid certificate")).toBeVisible()
    expect(navigation.replace).toHaveBeenCalledWith(`/verify/${code}`)
  })

  it("shows the revocation date", async () => {
    record = {
      ...record,
      status: "REVOKED",
      revoked_at: "2026-04-02T05:00:00Z",
    }
    renderWithProviders(<CertificateVerificationPage certificateId={code} />)
    expect(await screen.findByText("Certificate revoked")).toBeVisible()
    expect(screen.getByText(/Revoked on 2 April 2026/)).toBeVisible()
    expect(pictures).toEqual([])
    expect(screen.queryByTitle(`Certificate ${code}`)).toBeNull()
  })

  it("explains an unknown ID and offers another lookup", async () => {
    renderWithProviders(
      <CertificateVerificationPage certificateId="YVIA-2026-0000-0000" />
    )
    expect(await screen.findByText("No certificate with this ID")).toBeVisible()
    expect(screen.getByLabelText("Certificate ID")).toHaveValue(
      "YVIA-2026-0000-0000"
    )
  })

  it("separates a network failure from a fake certificate", async () => {
    server.use(http.get(verifyUrl, () => HttpResponse.error()))
    renderWithProviders(<CertificateVerificationPage certificateId={code} />)
    expect(
      await screen.findByText(
        "The check could not be completed",
        {},
        { timeout: 8000 }
      )
    ).toBeVisible()
    expect(screen.getByRole("button", { name: "Try again" })).toBeVisible()
  })

  it("compares a chosen PDF with the issued fingerprint on the device", async () => {
    const user = userEvent.setup()
    renderWithProviders(<CertificateVerificationPage certificateId={code} />)
    await screen.findByText("Valid certificate")
    const input =
      document.querySelector<HTMLInputElement>('input[type="file"]')!
    await user.upload(input, pdf)
    expect(await screen.findByText("This file is the original")).toBeVisible()
    await user.upload(
      input,
      new File(["%PDF-1.7 edited certificate"], "edited.pdf", {
        type: "application/pdf",
      })
    )
    expect(
      await screen.findByText("This file is not the issued PDF")
    ).toBeVisible()
  })
})
