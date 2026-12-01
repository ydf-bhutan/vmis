import { apiRequest, ApiError } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { getAccessToken } from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"
import { getCountryOptions } from "@/features/locations/api/locations-api"
import type {
  AccountInput,
  DirectoryItem,
  Organization,
  RegistrationOptions,
} from "@/features/registration/types/api"

let expectedOwner: string | null = null
let validatedToken: string | null = null
export function setRegistrationOwner(id: string) {
  expectedOwner = id
  validatedToken = null
}
async function checkOwner(token: string): Promise<string> {
  if (expectedOwner && token !== validatedToken) {
    const response = await apiRequest<ApiResponse<{ id: string }>>(
      "/api/v1/auth/me",
      { headers: { Authorization: `Bearer ${token}` } }
    )
    if (response.data.id !== expectedOwner)
      throw new Error(
        "Your signed-in account changed. Sign in again before continuing registration."
      )
    validatedToken = token
  }
  return token
}

export async function registrationRequest<T>(
  path: string,
  method = "GET",
  body?: unknown,
  getHeaders?: () => Promise<Record<string, string>>
): Promise<T> {
  async function send(token: string) {
    return apiRequest<ApiResponse<T>>(`/api/v1${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${await checkOwner(token)}`,
        ...(await getHeaders?.()),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    })
  }
  const token = getAccessToken() ?? (await refreshAccessToken())
  try {
    return (await send(token)).data
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error
    return (await send(await refreshAccessToken())).data
  }
}

export async function ownRecords<T>(
  path: string,
  filters: Record<string, string> = {}
): Promise<T[]> {
  const token = getAccessToken() ?? (await refreshAccessToken())
  const rows: T[] = []
  for (let page = 1; page <= 100; page++) {
    const params = new URLSearchParams({
      ...filters,
      page: String(page),
      page_size: "100",
    })
    const url = `/api/v1${path}?${params}`
    let result: PaginatedApiResponse<T>
    try {
      result = await apiRequest<PaginatedApiResponse<T>>(url, {
        headers: {
          Authorization: `Bearer ${await checkOwner(getAccessToken() ?? token)}`,
        },
      })
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error
      result = await apiRequest<PaginatedApiResponse<T>>(url, {
        headers: {
          Authorization: `Bearer ${await checkOwner(await refreshAccessToken())}`,
        },
      })
    }
    rows.push(...result.data)
    if (!result.meta.has_next) return rows
  }
  throw new Error("Too many records to reconcile. Please contact support.")
}

export async function registerAccount(
  data: AccountInput,
  turnstileToken?: string
) {
  return (
    await apiRequest<ApiResponse<{ id: string }>>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(data),
      ...(turnstileToken
        ? { headers: { "X-Turnstile-Token": turnstileToken } }
        : {}),
    })
  ).data
}

export async function getRegistrationOptions(signal?: AbortSignal) {
  const response = await apiRequest<ApiResponse<RegistrationOptions>>(
    "/api/v1/onboarding/options",
    { signal }
  )
  return response.data
}

export async function loadDirectory(signal?: AbortSignal) {
  const [countries, organizationTypes, policies, qualifications] =
    await Promise.all([
      getCountryOptions(false, signal),
      apiRequest<ApiResponse<DirectoryItem[]>>("/api/v1/organization-types", {
        signal,
      }),
      getRegistrationOptions(signal),
      publicCatalog<DirectoryItem>("/public/qualifications", signal),
    ])
  const country = countries.find((row) => row.is_bhutan)
  const districts = country
    ? await publicCatalog<DirectoryItem>(
        `/locations/areas?country_id=${encodeURIComponent(country.id)}&location_type_code=DZONGKHAG`,
        signal
      )
    : []
  return {
    countries,
    qualifications,
    districts,
    organizationTypes: organizationTypes.data,
    policies,
  }
}

export async function publicCatalog<T>(
  path: string,
  signal?: AbortSignal
): Promise<T[]> {
  const rows: T[] = []
  for (let page = 1; page <= 100; page++) {
    const separator = path.includes("?") ? "&" : "?"
    const result = await apiRequest<PaginatedApiResponse<T>>(
      `/api/v1${path}${separator}page=${page}&page_size=100`,
      { signal }
    )
    rows.push(...result.data)
    if (!result.meta.has_next) return rows
  }
  throw new Error(
    "The registration catalog is too large to load. Please contact support."
  )
}

export async function findOrganizations(
  locationId: string,
  search: string,
  page: number,
  signal?: AbortSignal,
  countryId?: string
) {
  const query = new URLSearchParams({
    search,
    page: String(page),
    page_size: "20",
  })
  if (locationId) {
    query.set("location_id", locationId)
    query.set("include_descendants", "true")
  }
  if (countryId) query.set("country_id", countryId)
  query.set("include_unlocated", "true")
  return apiRequest<PaginatedApiResponse<Organization>>(
    `/api/v1/organizations?${query}`,
    { signal }
  )
}

type Upload = {
  file_id: string
  upload_session_id: string
  upload_type: "SINGLE" | "MULTIPART"
  upload_url: string | null
  required_headers: Record<string, string>
  part_size_bytes: number | null
  total_parts: number | null
}
type Part = { upload_url: string; required_headers: Record<string, string> }
const uploaded = new WeakMap<File, Map<string, Promise<string>>>()

async function storagePut(
  url: string,
  headers: Record<string, string>,
  body: Blob
) {
  const target = new URL(url)
  if (
    target.protocol !== "https:" &&
    !(process.env.NODE_ENV === "development" && target.protocol === "http:")
  )
    throw new Error("The document upload address must use HTTPS.")
  try {
    const response = await fetch(url, {
      method: "PUT",
      body,
      headers,
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "no-referrer",
    })
    if (!response.ok) throw new Error("Upload failed")
    return response
  } catch {
    throw new Error(
      "Your document could not be uploaded. Check your connection and try again."
    )
  }
}

export function uploadDocument(
  file: File,
  purpose:
    | "GUARDIAN_CONSENT"
    | "PORTFOLIO_EVIDENCE"
    | "PROGRAMME_REPORT_PDF"
    | "ORGANIZATION_REGISTRATION_CERTIFICATE"
    | "COORDINATOR_DOCUMENT",
  ownerId: string,
  request: typeof registrationRequest = registrationRequest
): Promise<string> {
  const key = `${ownerId}:${purpose}`
  let cache = uploaded.get(file)
  if (!cache) {
    cache = new Map()
    uploaded.set(file, cache)
  }
  const cached = cache.get(key)
  if (cached) return cached
  const upload = (async () => {
    if (
      file.size <= 0 ||
      file.size > 10 * 1024 * 1024 ||
      !file.name.toLowerCase().endsWith(".pdf")
    )
      throw new Error("Choose a PDF no larger than 10 MB.")
    const session = await request<Upload>("/files/uploads", "POST", {
      filename: file.name,
      content_type: "application/pdf",
      size_bytes: file.size,
      purpose,
    })
    if (session.upload_type === "MULTIPART") {
      const parts: { part_number: number; etag: string }[] = []
      try {
        if (!session.part_size_bytes || !session.total_parts)
          throw new Error("Upload details are incomplete.")
        for (let number = 1; number <= session.total_parts; number++) {
          const part = await request<Part>(
            `/files/multipart/${session.upload_session_id}/parts/${number}/presign`,
            "POST"
          )
          const response = await storagePut(
            part.upload_url,
            part.required_headers,
            file.slice(
              (number - 1) * session.part_size_bytes,
              number * session.part_size_bytes
            )
          )
          const etag = response.headers.get("ETag")
          if (!etag)
            throw new Error(
              "The upload service must expose its ETag header. Please contact support."
            )
          parts.push({ part_number: number, etag })
        }
        const result = await request<{
          id: string
          status: string
        }>(`/files/multipart/${session.upload_session_id}/complete`, "POST", {
          parts,
        })
        if (result.status !== "READY")
          throw new Error("The document is not ready. Please try again.")
        return result.id
      } catch (error) {
        await request(
          `/files/multipart/${session.upload_session_id}/abort`,
          "POST"
        ).catch(() => undefined)
        throw error
      }
    }
    if (!session.upload_url)
      throw new Error("The upload service did not provide an upload address.")
    await storagePut(session.upload_url, session.required_headers, file)
    const result = await request<{ id: string; status: string }>(
      `/files/uploads/${session.upload_session_id}/complete`,
      "POST"
    )
    if (result.status !== "READY")
      throw new Error("The document is not ready. Please try again.")
    return result.id
  })()
  cache.set(key, upload)
  void upload.catch(() => cache?.delete(key))
  return upload
}
