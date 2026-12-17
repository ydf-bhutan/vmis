import { describe, expect, it } from "vitest"

import {
  checkCertificatePdf,
  sha256Hex,
  tidyCertificateReference,
} from "./certificate-fingerprint"

const pdf = new Blob(["%PDF-1.7 sample certificate"], {
  type: "application/pdf",
})

describe("certificate fingerprint", () => {
  it("hashes bytes as lowercase hex", async () => {
    expect(await sha256Hex(new TextEncoder().encode("abc").buffer)).toBe(
      "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )
  })

  it("matches only the exact stored file", async () => {
    const expected = await sha256Hex(pdf)
    expect(await checkCertificatePdf(pdf, expected.toUpperCase())).toBe("MATCH")
    const edited = new Blob(["%PDF-1.7 sample certificatE"])
    expect(await checkCertificatePdf(edited, expected)).toBe("DIFFERENT")
  })

  it("rejects files that are not PDFs and records without a fingerprint", async () => {
    expect(await checkCertificatePdf(new Blob(["hello"]), "00")).toBe("NOT_PDF")
    expect(await checkCertificatePdf(new Blob([]), "00")).toBe("NOT_PDF")
    expect(await checkCertificatePdf(pdf, null)).toBe("UNAVAILABLE")
  })

  it("tidies typed references", () => {
    expect(tidyCertificateReference(" yvia-2026-ab12 cd34 ")).toBe(
      "YVIA-2026-AB12CD34"
    )
    expect(
      tidyCertificateReference("6F1C2B9A-0D4E-4F7A-9B1C-2D3E4F5A6B7C")
    ).toBe("6f1c2b9a-0d4e-4f7a-9b1c-2d3e4f5a6b7c")
  })
})
