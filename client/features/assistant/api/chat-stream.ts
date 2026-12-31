import { refreshAccessToken } from "@/features/auth/api/auth-api"
import {
  clearAccessToken,
  getAccessToken,
} from "@/features/auth/lib/access-token"
import {
  ApiError,
  getApiBaseUrl,
  readRetryAfter,
  retryMessage,
} from "@/lib/api/http"
import { isAssistantAction, type AssistantAction } from "./actions"

export type ChatTurn = { role: "user" | "assistant"; content: string }
export type ReportContext = {
  dataset: "activity" | "yvia" | "upshift" | "work_plan"
  date_from: string
  date_to: string
  organization_id?: string
  dzongkhag_id?: string
  event_type_id?: string
  event_status?: string
  year?: number
}
export type ChatInput = {
  conversation_id: string
  turn_id: string
  content: string
  create: boolean
  report_context?: ReportContext
  // The dashboard page Vimo was opened from; the server only uses known pages.
  page_path?: string
}
export type StreamHandlers = {
  onText: (text: string) => void
  onThinking?: (text: string) => void
  // What Vimo is looking up now, in words written by the server.
  onProgress?: (label: string) => void
  // A change Vimo offered; nothing happens until the user confirms it.
  onAction?: (action: AssistantAction) => void
  onStart?: () => void
}

export async function streamChat(
  input: ChatTurn[] | ChatInput,
  signal: AbortSignal,
  { onText, onThinking, onProgress, onAction, onStart }: StreamHandlers,
  sessionId?: string
): Promise<void> {
  const requestId = Array.isArray(input) ? crypto.randomUUID() : undefined
  async function send(token: string) {
    return fetch(`${getApiBaseUrl()}/api/v1/assistant/chat/stream`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
        Accept: "text/event-stream",
      },
      body: JSON.stringify(
        Array.isArray(input)
          ? { messages: input, session_id: sessionId, request_id: requestId }
          : input
      ),
      credentials: "omit",
      cache: "no-store",
      signal,
    })
  }
  let token = getAccessToken() ?? (await refreshAccessToken())
  let response = await send(token)
  if (response.status === 401 && !signal.aborted) {
    if (getAccessToken() !== token)
      throw new Error("Your session changed. Please try again.")
    clearAccessToken()
    token = await refreshAccessToken()
    response = await send(token)
    if (response.status === 401 && getAccessToken() === token)
      clearAccessToken()
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null)
    const detail =
      body && typeof body === "object" && "detail" in body ? body.detail : null
    const retryAfter =
      response.status === 429 ? readRetryAfter(response.headers) : undefined
    throw new ApiError(
      retryMessage(
        typeof detail === "string"
          ? detail
          : "Could not start the conversation. Please try again.",
        retryAfter
      ),
      response.status,
      undefined,
      [],
      retryAfter
    )
  }
  if (
    !response.body ||
    !response.headers.get("content-type")?.includes("text/event-stream")
  )
    throw new Error("The response stream is unavailable.")

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ""
  let completed = false
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      buffer = buffer.replace(/\r\n/g, "\n")
      if (buffer.length > 262144)
        throw new Error("The response stream is invalid.")
      let end: number
      while ((end = buffer.indexOf("\n\n")) >= 0) {
        const frame = buffer.slice(0, end)
        buffer = buffer.slice(end + 2)
        const kind = frame
          .split("\n")
          .find((line) => line.startsWith("event:"))
          ?.slice(6)
          .trim()
        const data = frame
          .split("\n")
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart())
          .join("\n")
        if (!data) continue
        let payload: {
          text?: unknown
          label?: unknown
          message?: unknown
          code?: unknown
        }
        try {
          payload = JSON.parse(data) as typeof payload
        } catch {
          throw new Error("The response stream is invalid.")
        }
        if (kind === "delta" && typeof payload.text === "string")
          onText(payload.text)
        if (kind === "start") onStart?.()
        if (kind === "thinking" && typeof payload.text === "string")
          onThinking?.(payload.text)
        if (kind === "progress" && typeof payload.label === "string")
          onProgress?.(payload.label)
        if (kind === "action" && isAssistantAction(payload)) onAction?.(payload)
        if (
          kind === "error" &&
          (payload.code === "vimo_daily_quota" ||
            payload.code === "vimo_monthly_budget") &&
          typeof payload.message === "string"
        ) {
          throw new ApiError(payload.message, 429, payload.code)
        }
        if (kind === "error")
          throw new Error(
            typeof payload.message === "string"
              ? payload.message
              : "The response failed."
          )
        if (kind === "done") {
          completed = true
          return
        }
      }
    }
    if (!completed)
      throw new Error("The response was interrupted. Please try again.")
  } finally {
    await reader.cancel().catch(() => undefined)
  }
}
