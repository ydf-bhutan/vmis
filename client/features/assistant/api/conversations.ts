import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { AssistantAction } from "./actions"

export type Conversation = { id: string; title: string; updated_at: string }
export type SavedTurn = {
  id: string
  prompt: string
  answer: string | null
  status: "complete" | "interrupted" | "responding" | "restricted"
  submitted_at?: string | null
  answered_at?: string | null
  // Changes Vimo offered in this turn, with their current server status.
  actions?: AssistantAction[]
  // What happened to Vimo's memory of the chat after this turn.
  context_change?: "compacting" | "compacted" | "cleared" | null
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

/** `compacted` is false for a short chat; `remaining` means only part was done. */
export type CompactionResult = { compacted: boolean; remaining: boolean }

/** Summarizes older messages. Aborting stops the work on the server too. */
export async function compactConversation(id: string, signal: AbortSignal) {
  const { data } = await authenticatedApiRequest<{
    data: CompactionResult
  }>(`${base}/${encodeURIComponent(id)}/compact`, {
    method: "POST",
    body: JSON.stringify({ request_id: crypto.randomUUID() }),
    signal,
  })
  return data
}

export function clearConversationContext(id: string) {
  return authenticatedApiRequest<void>(
    `${base}/${encodeURIComponent(id)}/clear-context`,
    { method: "POST" }
  )
}

export function deleteConversation(id: string) {
  return authenticatedApiRequest<void>(`${base}/${encodeURIComponent(id)}`, {
    method: "DELETE",
  })
}
