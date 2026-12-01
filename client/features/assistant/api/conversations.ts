import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { AssistantCapability } from "./chat-stream"
import type { interpretShortlistRequest } from "@/features/volunteer-shortlisting/api/shortlists-api"
import type {
  SelectionPolicy,
  SelectionRun,
} from "@/features/volunteer-shortlisting/types"
import type { ShortlistClarification } from "@/features/volunteer-shortlisting/components/find-with-vimo"

export type SavedShortlistStep = {
  id: string
  kind: "criteria" | "preview" | "selection" | "note"
  intent?: Awaited<ReturnType<typeof interpretShortlistRequest>>
  run?: SelectionRun
  clarification?: ShortlistClarification
  policy?: SelectionPolicy
  labels?: Record<string, string>
}

export type Conversation = { id: string; title: string; updated_at: string }
export type SavedTurn = {
  id: string
  prompt: string
  answer: string | null
  status: "complete" | "interrupted" | "responding" | "restricted"
  submitted_at?: string | null
  answered_at?: string | null
  capability?: AssistantCapability | null
  shortlist?: SavedShortlistStep | null
  hide_prompt?: boolean
}
export type TurnPage = { items: SavedTurn[]; next_before: number | null }
type ConversationPage = { items: Conversation[]; next_cursor: string | null }
const base = "/api/v1/assistant/conversations"

export const conversationKeys = {
  list: (ownerId?: string) => ["vimo", ownerId, "conversations"] as const,
  turns: (ownerId: string | undefined, id: string) =>
    ["vimo", ownerId, "turns", id] as const,
}

export async function listConversations(
  cursor: string | null,
  signal: AbortSignal,
  search = ""
) {
  const query = new URLSearchParams()
  if (cursor) query.set("cursor", cursor)
  if (search) query.set("search", search)
  const { data } = await authenticatedApiRequest<{ data: ConversationPage }>(
    query.size ? `${base}?${query}` : base,
    { signal, cache: "no-store" }
  )
  return data
}

export function renameConversation(id: string, title: string) {
  return authenticatedApiRequest<void>(`${base}/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify({ title }),
  })
}

export async function readTurns(
  id: string,
  before: number | null,
  signal: AbortSignal
) {
  const query = before === null ? "" : `?before=${before}`
  const { data } = await authenticatedApiRequest<{ data: TurnPage }>(
    `${base}/${encodeURIComponent(id)}/turns${query}`,
    { signal, cache: "no-store" }
  )
  return data
}

export function deleteConversation(id: string) {
  return authenticatedApiRequest<void>(`${base}/${encodeURIComponent(id)}`, {
    method: "DELETE",
  })
}
