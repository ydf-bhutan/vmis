import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

type UploadSession = {
  file_id: string
  upload_session_id: string
  upload_type: "SINGLE" | "MULTIPART"
  upload_url: string | null
  required_headers: Record<string, string>
}

/** Sends one file straight to storage and returns its ID for the form. */
export async function uploadFile(
  file: File,
  {
    purpose,
    contentType = file.type,
    onProgress,
    signal,
  }: {
    purpose: string
    /** Set it when the browser does not know the file type, such as Markdown. */
    contentType?: string
    onProgress?: (percent: number) => void
    signal?: AbortSignal
  }
) {
  const created = (
    await request<ApiResponse<UploadSession>>("/api/v1/files/uploads", {
      method: "POST",
      signal,
      body: JSON.stringify({
        filename: file.name,
        content_type: contentType,
        size_bytes: file.size,
        purpose,
      }),
    })
  ).data
  if (created.upload_type !== "SINGLE" || !created.upload_url) {
    throw new Error("This file is too large to upload here.")
  }
  await new Promise<void>((resolve, reject) => {
    signal?.throwIfAborted()
    const xhr = new XMLHttpRequest()
    const abort = () => xhr.abort()
    const cleanup = () => signal?.removeEventListener("abort", abort)
    xhr.open("PUT", created.upload_url!)
    Object.entries(created.required_headers).forEach(([key, value]) =>
      xhr.setRequestHeader(key, value)
    )
    xhr.upload.onprogress = (event) =>
      event.lengthComputable &&
      onProgress?.(Math.round((event.loaded / event.total) * 100))
    xhr.onload = () => {
      cleanup()
      if (xhr.status >= 200 && xhr.status < 300) resolve()
      else reject(new Error("The file could not be uploaded. Try again."))
    }
    xhr.onerror = () => {
      cleanup()
      reject(new Error("The file could not be uploaded. Try again."))
    }
    xhr.onabort = () => {
      cleanup()
      reject(new DOMException("The upload was cancelled.", "AbortError"))
    }
    signal?.addEventListener("abort", abort, { once: true })
    xhr.send(file)
  })
  await request(
    `/api/v1/files/uploads/${encodeURIComponent(created.upload_session_id)}/complete`,
    { method: "POST", signal }
  )
  onProgress?.(100)
  return created.file_id
}

/** `keepPage` leaves a page with unsaved work alone. */
export function openDownload(url: string, { keepPage = false } = {}) {
  const parsed = new URL(url)
  if (
    parsed.protocol !== "https:" &&
    !(
      process.env.NODE_ENV === "development" &&
      ["localhost", "127.0.0.1"].includes(parsed.hostname)
    )
  ) {
    throw new Error("The download destination is not trusted.")
  }
  if (!keepPage) {
    window.location.assign(parsed.toString())
    return
  }
  const link = document.createElement("a")
  link.href = parsed.toString()
  link.target = "_blank"
  link.rel = "noopener noreferrer"
  link.click()
}
