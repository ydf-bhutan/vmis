export type ApiErrorPayload = {
  detail?: unknown
  message?: unknown
}

const blockingReasonMessages: Record<string, string> = {
  ACCOUNT_NOT_ACTIVE: "Your account must be active before you can register.",
  EMAIL_NOT_VERIFIED: "Verify your email address before you can register.",
  VOLUNTEER_ROLE_NOT_ASSIGNED:
    "You need an approved volunteer application or a staff role that can take part in events.",
  PROFILE_INCOMPLETE: "Complete your personal details before you can register.",
  ORGANIZATION_MEMBERSHIP_NOT_ACTIVE:
    "Your organization / institution membership must be active before you can register.",
  PARENT_GUARDIAN_CONSENT_NOT_VERIFIED:
    "A parent or guardian’s consent must be verified before you can register.",
}

function friendlyApiMessage(message: string): string {
  const permissionError = message.match(
    /^Insufficient permissions: requires ([\w.]+)$/i
  )
  if (permissionError) {
    const permission = permissionError[1].split(".")[0].replaceAll("_", " ")
    return `You don’t have permission to access ${permission}.`
  }
  return message
}

function getBlockingReasonMessage(reasons: unknown): string | null {
  if (!Array.isArray(reasons) || reasons.length === 0) return null
  const messages = reasons
    .filter((reason): reason is string => typeof reason === "string")
    .map(
      (reason) =>
        blockingReasonMessages[reason] ??
        reason.toLowerCase().replaceAll("_", " ")
    )
  if (messages.length === 0) return null
  return `You can’t register for this event yet. ${messages.join(" ")}`
}

export type ApiValidationIssue = { loc: (string | number)[]; msg: string }

export function readRetryAfter(headers: Headers): number | undefined {
  const value = headers.get("Retry-After")
  if (value && /^\d{1,6}$/.test(value)) {
    return Math.min(3600, Number(value))
  }
}

export function retryMessage(message: string, seconds?: number): string {
  if (!seconds) return message
  const count = seconds < 60 ? seconds : Math.ceil(seconds / 60)
  const unit = seconds < 60 ? "second" : "minute"
  return `Too many attempts. Try again in ${count} ${unit}${count === 1 ? "" : "s"}.`
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
    public readonly validationErrors: readonly ApiValidationIssue[] = [],
    public readonly retryAfterSeconds?: number,
    public readonly relatedPath?: string
  ) {
    super(message)
    this.name = "ApiError"
  }
}

export function isTransientApiError(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    (error.status === 0 || error.status === 429 || error.status >= 500)
  )
}

export function getApiBaseUrl(): string {
  const configuredBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL
  const baseUrl =
    configuredBaseUrl ||
    (process.env.NODE_ENV === "development" ? "http://localhost:8000" : null)

  if (!baseUrl) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL must be configured for this deployment"
    )
  }

  let parsedUrl: URL
  try {
    parsedUrl = new URL(baseUrl)
  } catch {
    throw new Error("NEXT_PUBLIC_API_BASE_URL must be an absolute API origin")
  }

  const isLocalDevelopmentHttp =
    process.env.NODE_ENV === "development" &&
    parsedUrl.protocol === "http:" &&
    ["localhost", "127.0.0.1"].includes(parsedUrl.hostname)
  if (parsedUrl.protocol !== "https:" && !isLocalDevelopmentHttp) {
    throw new Error("The VMIS API must use HTTPS outside local development")
  }
  if (
    parsedUrl.pathname !== "/" ||
    parsedUrl.username ||
    parsedUrl.password ||
    parsedUrl.search ||
    parsedUrl.hash
  ) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL must be an origin without credentials or query parameters"
    )
  }

  return parsedUrl.toString().replace(/\/$/, "")
}

function getErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") {
    return fallback
  }

  const errorPayload = payload as ApiErrorPayload
  if (typeof errorPayload.detail === "string") {
    return friendlyApiMessage(errorPayload.detail)
  }
  if (errorPayload.detail && typeof errorPayload.detail === "object") {
    const detail = errorPayload.detail as Record<string, unknown>
    const reasonMessage = getBlockingReasonMessage(detail.blocking_reasons)
    if (reasonMessage) return reasonMessage
    if (typeof detail.message === "string") {
      return friendlyApiMessage(detail.message)
    }
  }
  if (typeof errorPayload.message === "string") {
    return friendlyApiMessage(errorPayload.message)
  }
  if (Array.isArray(errorPayload.detail)) {
    const messages = errorPayload.detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          return String(item.msg)
        }
        return null
      })
      .filter((message): message is string => message !== null)

    if (messages.length > 0) {
      return messages.join(" ")
    }
  }

  return fallback
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
  responseType: "json" | "blob" = "json"
): Promise<T> {
  const requestUrl = `${getApiBaseUrl()}${path}`
  const headers = new Headers(init.headers)
  if (!headers.has("Accept"))
    headers.set(
      "Accept",
      responseType === "blob" ? "application/octet-stream" : "application/json"
    )
  if (
    init.body &&
    !headers.has("Content-Type") &&
    !(typeof FormData !== "undefined" && init.body instanceof FormData)
  ) {
    headers.set("Content-Type", "application/json")
  }

  let response: Response
  try {
    response = await fetch(requestUrl, {
      ...init,
      headers,
      cache: "no-store",
      credentials: init.credentials ?? "include",
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error
    }
    throw new ApiError(
      "Unable to connect to the VMIS API. Check your connection and try again.",
      0
    )
  }

  if (response.ok && responseType === "blob")
    return (await response.blob()) as T
  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const fallback =
      response.statusText || "The request could not be completed."
    const detail = (payload as ApiErrorPayload | null)?.detail
    const code =
      detail &&
      typeof detail === "object" &&
      "code" in detail &&
      typeof detail.code === "string"
        ? detail.code
        : undefined
    const retryAfter =
      response.status === 429 ? readRetryAfter(response.headers) : undefined
    throw new ApiError(
      retryMessage(getErrorMessage(payload, fallback), retryAfter),
      response.status,
      code,
      Array.isArray(detail)
        ? detail
            .filter((issue): issue is ApiValidationIssue =>
              Boolean(
                issue &&
                typeof issue === "object" &&
                Array.isArray(issue.loc) &&
                issue.loc.every(
                  (part: unknown) =>
                    typeof part === "string" || typeof part === "number"
                ) &&
                typeof issue.msg === "string"
              )
            )
            .map((issue) => ({ loc: issue.loc, msg: issue.msg }))
        : [],
      retryAfter,
      detail &&
        typeof detail === "object" &&
        "related_path" in detail &&
        typeof detail.related_path === "string" &&
        /^\/dashboard\/(my-participation|events\/[\da-f-]{36})$/.test(
          detail.related_path
        )
        ? detail.related_path
        : undefined
    )
  }

  return payload as T
}
