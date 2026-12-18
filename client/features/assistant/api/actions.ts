import { authenticatedApiRequest } from "@/lib/api/authenticated-request"

// "expired" and "interrupted" are derived by the server from stored state.
export type AssistantActionStatus =
  | "pending"
  | "executing"
  | "completed"
  | "failed"
  | "cancelled"
  | "expired"
  | "interrupted"

export type AssistantAction = {
  id: string
  kind: string
  title: string
  summary: string
  confirm_label: string
  details: { label: string; value: string }[]
  status: AssistantActionStatus
  expires_at: string
  result: {
    message: string
    href: string | null
    link_label: string | null
  } | null
}

const base = "/api/v1/assistant/actions"

async function decide(id: string, decision: "confirm" | "cancel") {
  const { data } = await authenticatedApiRequest<{ data: AssistantAction }>(
    `${base}/${encodeURIComponent(id)}/${decision}`,
    { method: "POST", cache: "no-store" }
  )
  return data
}

// Only the owner's confirmation runs a change; the server rechecks access first.
export const confirmAction = (id: string) => decide(id, "confirm")
export const cancelAction = (id: string) => decide(id, "cancel")

export function isAssistantAction(value: unknown): value is AssistantAction {
  if (!value || typeof value !== "object") return false
  const action = value as Partial<AssistantAction>
  return (
    typeof action.id === "string" &&
    typeof action.title === "string" &&
    typeof action.summary === "string" &&
    typeof action.confirm_label === "string" &&
    typeof action.status === "string" &&
    typeof action.expires_at === "string" &&
    Array.isArray(action.details)
  )
}
