import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import {
  setRegistrationOwner,
  uploadDocument,
} from "@/features/registration/api/registration-api"
import { server } from "@/tests/mocks/server"
import { uploadRegistrationCertificate } from "@/features/organizations/api/registration-certificates-api"

const origin = "https://api.vmis.test"
const storage = "https://storage.vmis.test/signed-upload"

beforeEach(() => {
  setRegistrationOwner("")
  setAccessToken("synthetic-access")
})

describe("registration document upload across API and storage", () => {
  it("uploads staff registration certificates with private API auth and no dependency on registration-owner state", async () => {
    setRegistrationOwner("unrelated-registration-owner")
    server.use(
      http.post(`${origin}/api/v1/files/uploads`, async ({ request }) => {
        expect(request.headers.get("authorization")).toBe(
          "Bearer synthetic-access"
        )
        expect(await request.json()).toMatchObject({
          purpose: "ORGANIZATION_REGISTRATION_CERTIFICATE",
        })
        return HttpResponse.json({
          data: {
            upload_session_id: "certificate-session",
            upload_type: "SINGLE",
            upload_url: storage,
            required_headers: {},
          },
        })
      }),
      http.put(storage, ({ request }) => {
        expect(request.headers.get("authorization")).toBeNull()
        return new HttpResponse(null, { status: 200 })
      }),
      http.post(
        `${origin}/api/v1/files/uploads/certificate-session/complete`,
        ({ request }) => {
          expect(request.headers.get("authorization")).toBe(
            "Bearer synthetic-access"
          )
          return HttpResponse.json({
            data: { id: "certificate-file", status: "READY" },
          })
        }
      )
    )
    await expect(
      uploadRegistrationCertificate(
        new File(["%PDF-synthetic"], "certificate.pdf", {
          type: "application/pdf",
        }),
        "staff-owner"
      )
    ).resolves.toBe("certificate-file")
  })

  it("uses the signed storage headers without sending the API bearer token", async () => {
    let uploadBody: unknown
    let storedBytes = ""
    let storageAuthorization: string | null = null
    let completed = false
    server.use(
      http.post(`${origin}/api/v1/files/uploads`, async ({ request }) => {
        expect(request.headers.get("authorization")).toBe(
          "Bearer synthetic-access"
        )
        uploadBody = await request.json()
        return HttpResponse.json({
          data: {
            file_id: "file-1",
            upload_session_id: "session-1",
            upload_type: "SINGLE",
            upload_url: storage,
            required_headers: { "x-upload-signature": "signed-value" },
          },
        })
      }),
      http.put(storage, async ({ request }) => {
        storedBytes = await request.text()
        storageAuthorization = request.headers.get("authorization")
        expect(request.headers.get("x-upload-signature")).toBe("signed-value")
        return new HttpResponse(null, { status: 200 })
      }),
      http.post(`${origin}/api/v1/files/uploads/session-1/complete`, () => {
        completed = true
        return HttpResponse.json({ data: { id: "file-1", status: "READY" } })
      })
    )
    const fetchSpy = vi.spyOn(globalThis, "fetch")
    const file = new File(["synthetic PDF bytes"], "consent.pdf", {
      type: "application/pdf",
    })

    await expect(
      uploadDocument(file, "GUARDIAN_CONSENT", "owner-1")
    ).resolves.toBe("file-1")
    expect(uploadBody).toMatchObject({
      filename: "consent.pdf",
      content_type: "application/pdf",
      size_bytes: file.size,
      purpose: "GUARDIAN_CONSENT",
    })
    expect(storedBytes).toBe("synthetic PDF bytes")
    expect(storageAuthorization).toBeNull()
    expect(completed).toBe(true)
    expect(fetchSpy).toHaveBeenCalledWith(
      storage,
      expect.objectContaining({ credentials: "omit", redirect: "error" })
    )
  })

  it("reports a failed storage transfer and never completes the upload", async () => {
    let completed = false
    server.use(
      http.post(`${origin}/api/v1/files/uploads`, () =>
        HttpResponse.json({
          data: {
            file_id: "file-2",
            upload_session_id: "session-2",
            upload_type: "SINGLE",
            upload_url: storage,
            required_headers: {},
          },
        })
      ),
      http.put(storage, () => new HttpResponse(null, { status: 503 })),
      http.post(`${origin}/api/v1/files/uploads/session-2/complete`, () => {
        completed = true
        return HttpResponse.json({ data: { id: "file-2", status: "READY" } })
      })
    )
    const file = new File(["synthetic PDF bytes"], "failed.pdf", {
      type: "application/pdf",
    })

    await expect(
      uploadDocument(file, "GUARDIAN_CONSENT", "owner-1")
    ).rejects.toThrow("could not be uploaded")
    expect(completed).toBe(false)
  })

  it("uploads every multipart chunk and submits the returned ETags", async () => {
    const chunks: string[] = []
    let completedBody: unknown
    server.use(
      http.post(`${origin}/api/v1/files/uploads`, () =>
        HttpResponse.json({
          data: {
            file_id: "file-3",
            upload_session_id: "session-3",
            upload_type: "MULTIPART",
            upload_url: null,
            required_headers: {},
            part_size_bytes: 2,
            total_parts: 2,
          },
        })
      ),
      http.post(
        `${origin}/api/v1/files/multipart/session-3/parts/:number/presign`,
        ({ params }) =>
          HttpResponse.json({
            data: {
              upload_url: `https://storage.vmis.test/part-${params.number}`,
              required_headers: { "x-part-signature": `part-${params.number}` },
            },
          })
      ),
      http.put(
        /https:\/\/storage\.vmis\.test\/part-[12]/,
        async ({ request }) => {
          chunks.push(await request.text())
          expect(request.headers.get("authorization")).toBeNull()
          const part = new URL(request.url).pathname.slice(-1)
          return new HttpResponse(null, {
            status: 200,
            headers: { ETag: `etag-${part}` },
          })
        }
      ),
      http.post(
        `${origin}/api/v1/files/multipart/session-3/complete`,
        async ({ request }) => {
          completedBody = await request.json()
          return HttpResponse.json({ data: { id: "file-3", status: "READY" } })
        }
      )
    )
    const file = new File(["abcd"], "multipart.pdf", {
      type: "application/pdf",
    })

    await expect(
      uploadDocument(file, "GUARDIAN_CONSENT", "owner-1")
    ).resolves.toBe("file-3")
    expect(chunks).toEqual(["ab", "cd"])
    expect(completedBody).toEqual({
      parts: [
        { part_number: 1, etag: "etag-1" },
        { part_number: 2, etag: "etag-2" },
      ],
    })
  })
})
