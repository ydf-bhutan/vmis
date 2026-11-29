import { afterEach, describe, expect, it, vi } from "vitest"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import {
  artworkError,
  safeArtworkUrl,
  uploadBadgeArtwork,
} from "./artwork-upload"

vi.mock("@/lib/api/authenticated-request", () => ({
  authenticatedApiRequest: vi.fn(),
}))
afterEach(() => {
  vi.mocked(authenticatedApiRequest).mockReset()
  vi.unstubAllGlobals()
})

function uploadFile() {
  const file = new File(["image"], "badge.png", { type: "image/png" })
  Object.defineProperty(file, "arrayBuffer", {
    value: async () => new Uint8Array([1, 2]).buffer,
  })
  vi.stubGlobal("crypto", {
    subtle: {
      digest: vi.fn().mockResolvedValue(new Uint8Array([0xab]).buffer),
    },
  })
  return file
}

const session = {
  file_id: "file-1",
  upload_session_id: "session-1",
  upload_type: "SINGLE",
  upload_url: "https://storage.example.com/object",
  required_headers: { "x-test": "value" },
  part_size_bytes: null,
  total_parts: null,
}

describe("badge artwork validation", () => {
  it("accepts matching PNG and SVG files within the size limit", () => {
    expect(
      artworkError(new File(["image"], "badge.PNG", { type: "image/png" }))
    ).toBeNull()
    expect(
      artworkError(new File(["<svg/>"], "badge.svg", { type: "image/svg+xml" }))
    ).toBeNull()
  })

  it("rejects empty, oversized, and mismatched artwork", () => {
    expect(
      artworkError(new File([], "badge.png", { type: "image/png" }))
    ).toBeTruthy()
    expect(
      artworkError(new File(["large"], "badge.png", { type: "image/png" }), 2)
    ).toBeTruthy()
    expect(
      artworkError(new File(["image"], "badge.jpg", { type: "image/png" }))
    ).toBe("Choose a PNG or SVG file.")
  })

  it("allows HTTPS uploads and rejects credentials and unsafe protocols", () => {
    expect(safeArtworkUrl("https://storage.example.com/object")).toBe(
      "https://storage.example.com/object"
    )
    expect(() =>
      safeArtworkUrl("https://user:secret@storage.example.com/object")
    ).toThrow("Invalid artwork address")
    expect(() => safeArtworkUrl("javascript:alert(1)")).toThrow(
      "Invalid artwork address"
    )
  })

  it("uploads a single file without credentials and returns only a verified file ID", async () => {
    const request = vi.mocked(authenticatedApiRequest)
    request
      .mockResolvedValueOnce({ data: session } as never)
      .mockResolvedValueOnce({
        data: { id: "file-1", status: "READY" },
      } as never)
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 200 }))
    vi.stubGlobal("fetch", fetchMock)

    expect(await uploadBadgeArtwork(uploadFile(), 100)).toBe("file-1")
    expect(request).toHaveBeenCalledWith(
      "/api/v1/files/uploads",
      expect.objectContaining({ method: "POST" })
    )
    expect(fetchMock).toHaveBeenCalledWith(
      session.upload_url,
      expect.objectContaining({
        method: "PUT",
        credentials: "omit",
        redirect: "error",
        referrerPolicy: "no-referrer",
      })
    )
    expect(request).toHaveBeenCalledWith(
      "/api/v1/files/uploads/session-1/complete",
      { method: "POST" }
    )
  })

  it("cleans up a staged file when storage rejects the upload", async () => {
    const request = vi.mocked(authenticatedApiRequest)
    request
      .mockResolvedValueOnce({ data: session } as never)
      .mockResolvedValue({ data: null } as never)
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(null, { status: 403 }))
    )

    await expect(uploadBadgeArtwork(uploadFile(), 100)).rejects.toThrow(
      "Artwork upload failed"
    )
    expect(request).toHaveBeenCalledWith("/api/v1/files/file-1", {
      method: "DELETE",
    })
  })

  it("aborts an incomplete multipart upload before deleting its staged file", async () => {
    const request = vi.mocked(authenticatedApiRequest)
    request
      .mockResolvedValueOnce({
        data: { ...session, upload_type: "MULTIPART", upload_url: null },
      } as never)
      .mockResolvedValue({ data: null } as never)

    await expect(uploadBadgeArtwork(uploadFile(), 100)).rejects.toThrow(
      "Incomplete artwork upload details"
    )
    expect(request).toHaveBeenCalledWith(
      "/api/v1/files/multipart/session-1/abort",
      { method: "POST" }
    )
    expect(request).toHaveBeenCalledWith("/api/v1/files/file-1", {
      method: "DELETE",
    })
  })

  it("submits multipart ETags and returns the verified artwork ID", async () => {
    const request = vi.mocked(authenticatedApiRequest)
    request
      .mockResolvedValueOnce({
        data: {
          ...session,
          upload_type: "MULTIPART",
          upload_url: null,
          part_size_bytes: 2,
          total_parts: 1,
        },
      } as never)
      .mockResolvedValueOnce({
        data: {
          upload_url: session.upload_url,
          required_headers: session.required_headers,
        },
      } as never)
      .mockResolvedValueOnce({
        data: { id: "file-1", status: "READY" },
      } as never)
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(null, {
          status: 200,
          headers: { ETag: '"part-etag"' },
        })
      )
    )

    expect(await uploadBadgeArtwork(uploadFile(), 100)).toBe("file-1")
    expect(request).toHaveBeenCalledWith(
      "/api/v1/files/multipart/session-1/complete",
      {
        method: "POST",
        body: JSON.stringify({
          parts: [{ part_number: 1, etag: '"part-etag"' }],
        }),
      }
    )
  })
})
