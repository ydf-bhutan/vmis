import { ApiError } from "@/lib/api/http"

export async function loadPublicPageData<T>(
  load: (signal: AbortSignal) => Promise<T>
): Promise<T | undefined> {
  try {
    return await load(AbortSignal.timeout(2_500))
  } catch {
    // The browser can retry if the API is slow or unavailable to Next.js.
    return undefined
  }
}

export async function loadPublicDetail<T>(
  id: string,
  load: (id: string, signal: AbortSignal) => Promise<T>
): Promise<T | null | undefined> {
  if (!/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id)) return null

  return loadPublicPageData(async (signal) => {
    try {
      return await load(id, signal)
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
  })
}
