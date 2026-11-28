import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { NameProposal } from "./chat-stream"

export type Conversation = { id: string; title: string; updated_at: string }
export type SavedTurn = {
  id: string
  prompt: string
  answer: string | null
  status: "complete" | "interrupted" | "responding" | "restricted"
  proposal:
    | (NameProposal & {
        status: "pending" | "applied" | "rejected" | "expired"
      })
    | null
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
  signal: AbortSignal
) {
  const query = cursor ? `?cursor=${encodeURIComponent(cursor)}` : ""
  const { data } = await authenticatedApiRequest<{ data: ConversationPage }>(
    `${base}${query}`,
    { signal, cache: "no-store" }
  )
  return data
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
