"use client"

import { useEffect, useRef, useState } from "react"
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query"
import { ApiError } from "@/lib/api/http"
import {
  streamChat,
  type ChatTurn,
  type AssistantCapability,
  type ReportContext,
} from "../api/chat-stream"
import {
  conversationKeys,
  readTurns,
  type SavedTurn,
  type SavedShortlistStep,
} from "../api/conversations"
import type { ShortlistChatRef } from "@/features/volunteer-shortlisting/types"

export type ChatMessage = ChatTurn & {
  id: string
  status: "complete" | "streaming" | "failed" | "stopped"
  thinking?: string
  startedAt?: number
  durationMs?: number
  capability?: AssistantCapability
  shortlist?: SavedShortlistStep
  hidden?: boolean
}

function toMessages(turn: SavedTurn): [ChatMessage, ChatMessage] {
  const status = turn.status === "complete" ? "complete" : "stopped"
  const elapsed =
    Date.parse(turn.answered_at ?? "") - Date.parse(turn.submitted_at ?? "")
  const feedback = {
    complete: "",
    restricted:
      "This response is no longer available with your current access.",
    interrupted: "Response interrupted.",
    responding: "Vimo is responding in another window.",
  }
  return [
    {
      id: turn.id,
      role: "user",
      content: turn.prompt,
      status,
      hidden: turn.hide_prompt,
    },
    {
      id: `${turn.id}-reply`,
      role: "assistant",
      content: turn.answer ?? feedback[turn.status],
      status,
      capability: turn.capability ?? undefined,
      shortlist: turn.shortlist ?? undefined,
      durationMs:
        status === "complete" && Number.isFinite(elapsed) && elapsed > 0
          ? elapsed
          : undefined,
    },
  ]
}

export function useAssistant(
  ownerId?: string,
  onCapability?: (capability: AssistantCapability) => void
) {
  const client = useQueryClient()
  const [conversationId, setConversationId] = useState(() =>
    crypto.randomUUID()
  )
  const [saved, setSaved] = useState(false)
  const currentConversation = useRef(conversationId)
  const [overlay, setOverlay] = useState<ChatMessage[]>([])
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState("")
  const [failed, setFailed] = useState<{
    content: string
    id?: string
    reportContext?: ReportContext
  } | null>(null)
  const active = useRef<AbortController | null>(null)
  const generation = useRef(0)
  const turnsKey = conversationKeys.turns(ownerId, conversationId)
  const historyKey = conversationKeys.list(ownerId)
  const turns = useInfiniteQuery({
    queryKey: turnsKey,
    enabled: Boolean(ownerId && saved),
    queryFn: ({ pageParam, signal }) =>
      readTurns(conversationId, pageParam, signal),
    initialPageParam: null as number | null,
    getNextPageParam: (page) => page.next_before,
    retry: false,
    refetchInterval: (query) =>
      !busy && query.state.data?.pages[0]?.items.at(-1)?.status === "responding"
        ? 2000
        : false,
  })
  const records =
    turns.data?.pages
      .slice()
      .reverse()
      .flatMap((page) => page.items) ?? []
  const overlayId = overlay[0]?.id
  const savedOverlay = records.find((turn) => turn.id === overlayId)
  const showOverlay =
    overlayId &&
    (busy ||
      !savedOverlay ||
      (savedOverlay.status !== "complete" &&
        savedOverlay.status !== "restricted"))
  const messages = records
    .filter((turn) => !showOverlay || turn.id !== overlayId)
    .flatMap((turn) => {
      const [prompt, reply] = toMessages(turn)
      return [
        prompt,
        {
          ...reply,
          thinking:
            turn.id === overlayId && turn.status === "complete"
              ? overlay[1]?.thinking
              : undefined,
        },
      ]
    })
  if (showOverlay) messages.push(...overlay)
  const respondingElsewhere = !busy && records.at(-1)?.status === "responding"
  const loading = saved && turns.isPending
  const loadError = saved && turns.isError && !turns.isFetchNextPageError

  useEffect(
    () => () => {
      generation.current++
      active.current?.abort()
    },
    []
  )

  function send(
    text: string,
    retryId?: string,
    reportContext?: ReportContext
  ): boolean {
    const content = text.trim()
    if (
      !ownerId ||
      !content ||
      content.length > 2000 ||
      active.current ||
      respondingElsewhere ||
      loading ||
      loadError
    )
      return false
    const controller = new AbortController()
    active.current = controller
    const current = ++generation.current
    const id = retryId ?? crypto.randomUUID()
    const assistantId = `${id}-reply`
    const startedAt = performance.now()
    setOverlay([
      {
        id,
        role: "user",
        content,
        status: "streaming",
      },
      {
        id: assistantId,
        role: "assistant",
        content: "",
        status: "streaming",
        startedAt,
      },
    ])
    setBusy(true)
    setNotice("")
    setFailed(null)
    void (async () => {
      try {
        const append = (field: "content" | "thinking", delta: string) => {
          if (generation.current !== current) return
          setOverlay((previous) =>
            previous.map((message) =>
              message.id === assistantId
                ? { ...message, [field]: (message[field] ?? "") + delta }
                : message
            )
          )
        }
        await streamChat(
          {
            conversation_id: conversationId,
            turn_id: id,
            content,
            create: !saved,
            ...(reportContext && { report_context: reportContext }),
          },
          controller.signal,
          (delta) => append("content", delta),
          (delta) => append("thinking", delta),
          (capability) => {
            if (generation.current !== current) return
            onCapability?.(capability)
            setOverlay((previous) =>
              previous.map((message) =>
                message.id === assistantId
                  ? { ...message, capability }
                  : message
              )
            )
          },
          undefined,
          () => {
            if (generation.current === current) setSaved(true)
          }
        )
        if (generation.current !== current) return
        setSaved(true)
        const durationMs = performance.now() - startedAt
        setOverlay((previous) =>
          previous.map((message) => ({
            ...message,
            status: "complete",
            startedAt: undefined,
            durationMs: message.role === "assistant" ? durationMs : undefined,
          }))
        )
        void client.invalidateQueries({ queryKey: turnsKey })
      } catch (error) {
        if (generation.current !== current) return
        const stopped = controller.signal.aborted
        setOverlay((previous) =>
          previous.map((message) => ({
            ...message,
            status: stopped ? "stopped" : "failed",
            capability: undefined,
          }))
        )
        setNotice(
          stopped
            ? "Response stopped."
            : error instanceof Error
              ? error.message
              : "Could not get a response. Please try again."
        )
        if (
          !stopped &&
          error instanceof ApiError &&
          error.code === "vimo_daily_quota"
        ) {
          setFailed({ content, id, reportContext })
          return
        }
        try {
          // A lost connection can occur after PostgreSQL commits the answer.
          const page = await readTurns(
            conversationId,
            null,
            AbortSignal.timeout(8000)
          )
          if (generation.current !== current) return
          await client.cancelQueries({ queryKey: turnsKey })
          if (generation.current !== current) return
          client.setQueryData(turnsKey, { pages: [page], pageParams: [null] })
          setSaved(true)
          const stored = page.items.find((turn) => turn.id === id)
          if (
            stored?.status === "complete" ||
            stored?.status === "restricted"
          ) {
            setOverlay([])
            setNotice("")
          } else if (!stopped) {
            setFailed({ content, id: stored ? undefined : id, reportContext })
          }
        } catch (cause) {
          if (generation.current !== current) return
          if (!saved && cause instanceof ApiError && cause.status === 404) {
            if (!stopped) setFailed({ content, id, reportContext })
          } else if (!stopped) {
            setNotice(
              "The response was interrupted. Reopen this conversation to check whether it was saved."
            )
          }
        }
      } finally {
        if (generation.current === current) {
          active.current = null
          setBusy(false)
          void client.invalidateQueries({ queryKey: historyKey })
        }
      }
    })()
    return true
  }

  function switchConversation(id: string, exists: boolean) {
    if (active.current) return
    client.removeQueries({
      queryKey: conversationKeys.turns(ownerId, id),
      exact: true,
      type: "inactive",
    })
    if (id === conversationId && exists)
      void client.resetQueries({ queryKey: turnsKey, exact: true })
    currentConversation.current = id
    setConversationId(id)
    setSaved(exists)
    setOverlay([])
    setNotice("")
    setFailed(null)
  }

  function shortlistReference(
    id: string = crypto.randomUUID()
  ): ShortlistChatRef {
    return { conversation_id: conversationId, turn_id: id, create: !saved }
  }

  function shortlistSaved(ref: ShortlistChatRef) {
    if (ref.conversation_id === currentConversation.current) {
      setSaved(true)
      void client.invalidateQueries({ queryKey: turnsKey })
    }
    void client.invalidateQueries({ queryKey: historyKey })
  }

  return {
    ownerId,
    messages,
    busy,
    loading,
    respondingElsewhere,
    loadError,
    olderError: turns.isFetchNextPageError,
    hasOlder: turns.hasNextPage,
    loadingOlder: turns.isFetchingNextPage,
    loadOlder: () => turns.fetchNextPage(),
    reload: () => turns.refetch(),
    notice:
      savedOverlay?.status === "complete" ||
      savedOverlay?.status === "restricted"
        ? ""
        : notice,
    canRetry: Boolean(
      failed &&
      savedOverlay?.status !== "complete" &&
      savedOverlay?.status !== "restricted"
    ),
    retry: () =>
      failed && send(failed.content, failed.id, failed.reportContext),
    send,
    stop: () => active.current?.abort(),
    reset: () => switchConversation(crypto.randomUUID(), false),
    conversationId,
    shortlistReference,
    shortlistSaved,
    selectConversation: (id: string) => switchConversation(id, true),
  }
}
