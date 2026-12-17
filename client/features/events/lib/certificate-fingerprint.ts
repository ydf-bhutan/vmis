/** Lowercase hex SHA-256 of the bytes, computed in the browser. */
export async function sha256Hex(data: ArrayBuffer | Blob) {
  const bytes = data instanceof Blob ? await data.arrayBuffer() : data
  const digest = await crypto.subtle.digest("SHA-256", bytes)
  return Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("")
}

export type PdfCheck = "MATCH" | "DIFFERENT" | "NOT_PDF" | "UNAVAILABLE"

const MAX_PDF_BYTES = 10 * 1024 * 1024

/**
 * Compares a file with the fingerprint stored when the certificate was issued.
 * The file never leaves the browser.
 */
export async function checkCertificatePdf(
  file: Blob,
  expectedSha256: string | null
): Promise<PdfCheck> {
  if (!expectedSha256) return "UNAVAILABLE"
  if (!file.size || file.size > MAX_PDF_BYTES) return "NOT_PDF"
  const head = new Uint8Array(await file.slice(0, 5).arrayBuffer())
  if (String.fromCharCode(...head) !== "%PDF-") return "NOT_PDF"
  return (await sha256Hex(file)) === expectedSha256.toLowerCase()
    ? "MATCH"
    : "DIFFERENT"
}

/** Upper-cases and tidies a typed certificate ID for lookup. */
export function tidyCertificateReference(value: string) {
  const text = value.trim()
  if (
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(text)
  )
    return text.toLowerCase()
  return text.toUpperCase().replace(/\s+/g, "")
}
