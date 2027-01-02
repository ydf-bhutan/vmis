"use client"

import { useEffect, useRef, useState } from "react"
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query"
import { ApiError } from "@/lib/api/http"
import {
  streamChat,
  type ChatTurn,
  type ReportContext,
} from "../api/chat-stream"
import {
  clearConversationContext,
  compactConversation,
  conversationKeys,
  readTurns,
  type SavedTurn,
  type TurnPage,
} from "../api/conversations"
import type { AssistantAction } from "../api/actions"

export type ChatMessage = ChatTurn & {
  id: string
  status: "complete" | "streaming" | "failed" | "stopped"
  // Lookups so far, newest last; cleared when the answer continues.
  steps?: string[]
  // Every lookup has finished and the answer is being written.
  composing?: boolean
  startedAt?: number
  durationMs?: number
  actions?: AssistantAction[]
}

/** A change to what Vimo remembers, shown as a line in the chat. */
export type ContextMark = {
  // The message it follows.
  after: string
  kind: "compact" | "clear"
  status: "running" | "done" | "partial" | "unneeded" | "stopped" | "failed"
  message?: string
}

export type SendOptions = {
  retryId?: string
  reportContext?: ReportContext
  pagePath?: string
}

function replaceAction(
  actions: AssistantAction[] | undefined,
  next: AssistantAction
) {
  return actions?.map((action) => (action.id === next.id ? next : action))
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
    },
    {
      id: `${turn.id}-reply`,
      role: "assistant",
      content: turn.answer ?? feedback[turn.status],
      status,
      actions: turn.actions?.length ? turn.actions : undefined,
      durationMs:
        status === "complete" && Number.isFinite(elapsed) && elapsed > 0
          ? elapsed
          : undefined,
    },
  ]
}

function toContextMark(turn: SavedTurn): ContextMark[] {
  const after = `${turn.id}-reply`
  switch (turn.context_change) {
    case "compacting":
      return [{ after, kind: "compact", status: "running" }]
    case "compacted":
      return [{ after, kind: "compact", status: "done" }]
    case "cleared":
      return [{ after, kind: "clear", status: "done" }]
    default:
      return []
  }
}

export function useAssistant(ownerId?: string) {
  const client = useQueryClient()
  const [conversationId, setConversationId] = useState(() =>
    crypto.randomUUID()
  )
  const [saved, setSaved] = useState(false)
  const [overlay, setOverlay] = useState<ChatMessage[]>([])
  const [busy, setBusy] = useState(false)
  // Vimo's memory of this chat is being summarized or cleared.
  const [updatingContext, setUpdatingContext] = useState(false)
  const contextUpdate = useRef<AbortController | null>(null)
  // Commands from this window; the server keeps the lasting ones with the turns.
  const [commandMarks, setCommandMarks] = useState<ContextMark[]>([])
  const [notice, setNotice] = useState("")
  const [failed, setFailed] = useState<{
    content: string
    options: SendOptions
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
    refetchInterval: (query) => {
      const latest = query.state.data?.pages[0]?.items ?? []
      return (!busy && latest.at(-1)?.status === "responding") ||
        latest.some((turn) => turn.context_change === "compacting")
        ? 2000
        : false
    },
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
    .flatMap<ChatMessage>(toMessages)
  if (showOverlay) messages.push(...overlay)
  const contextMarks = [
    ...records
      .flatMap(toContextMark)
      .filter((saved) => !commandMarks.some((m) => m.after === saved.after)),
    ...commandMarks,
  ]
  const respondingElsewhere = !busy && records.at(-1)?.status === "responding"
  const loading = saved && turns.isPending
  const loadError = saved && turns.isError && !turns.isFetchNextPageError

  useEffect(
    () => () => {
      generation.current++
      active.current?.abort()
      contextUpdate.current?.abort()
    },
    []
  )

  function send(text: string, options: SendOptions = {}): boolean {
    const { retryId, reportContext, pagePath } = options
    const content = text.trim()
    if (
      !ownerId ||
      !content ||
      content.length > 2000 ||
      active.current ||
      contextUpdate.current ||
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
        const updateReply = (change: (reply: ChatMessage) => ChatMessage) => {
          if (generation.current !== current) return
          setOverlay((previous) =>
            previous.map((message) =>
              message.id === assistantId ? change(message) : message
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
            ...(pagePath && { page_path: pagePath }),
          },
          controller.signal,
          {
            onText: (delta) =>
              updateReply((reply) => ({
                ...reply,
                content: reply.content + delta,
                // Models often send blank lines before a lookup.
                ...(delta.trim() && { steps: undefined, composing: false }),
              })),
            onProgress: (label) =>
              updateReply((reply) => ({
                ...reply,
                steps: [
                  ...(reply.steps ?? []).filter((step) => step !== label),
                  label,
                ],
                composing: false,
              })),
            onComposing: () =>
              updateReply((reply) => ({ ...reply, composing: true })),
            onAction: (action) =>
              updateReply((reply) => ({
                ...reply,
                actions: [...(reply.actions ?? []), action],
              })),
            onStart: () => {
              if (generation.current === current) setSaved(true)
            },
          }
        )
        if (generation.current !== current) return
        setSaved(true)
        const durationMs = performance.now() - startedAt
        setOverlay((previous) =>
          previous.map((message) => ({
            ...message,
            status: "complete",
            steps: undefined,
            composing: undefined,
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
            steps: undefined,
            composing: undefined,
            // The server withdraws offers from a turn that did not finish.
            actions: undefined,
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
          setFailed({ content, options: { ...options, retryId: id } })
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
            setFailed({
              content,
              options: { ...options, retryId: stored ? undefined : id },
            })
          }
        } catch (cause) {
          if (generation.current !== current) return
          if (!saved && cause instanceof ApiError && cause.status === 404) {
            if (!stopped)
              setFailed({ content, options: { ...options, retryId: id } })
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
    if (active.current || contextUpdate.current) return
    client.removeQueries({
      queryKey: conversationKeys.turns(ownerId, id),
      exact: true,
      type: "inactive",
    })
    if (id === conversationId && exists)
      void client.resetQueries({ queryKey: turnsKey, exact: true })
    setConversationId(id)
    setSaved(exists)
    setOverlay([])
    setNotice("")
    setFailed(null)
    setCommandMarks([])
  }

  // Runs a memory command and shows its progress after the latest message.
  async function updateContext(kind: ContextMark["kind"]) {
    const after = messages.at(-1)?.id
    if (!after || active.current || contextUpdate.current) return
    const mark = (status: ContextMark["status"], message?: string) =>
      setCommandMarks((previous) => [
        ...previous.filter((item) => item.after !== after),
        { after, kind, status, message },
      ])
    const controller = new AbortController()
    contextUpdate.current = controller
    setUpdatingContext(true)
    mark("running")
    try {
      if (kind === "clear") {
        await clearConversationContext(conversationId)
        mark("done")
      } else {
        const { compacted, remaining } = await compactConversation(
          conversationId,
          controller.signal
        )
        mark(remaining ? "partial" : compacted ? "done" : "unneeded")
      }
    } catch (error) {
      if (controller.signal.aborted) {
        mark("stopped")
        return
      }
      mark(
        "failed",
        error instanceof Error
          ? error.message
          : "Could not update this chat. Please try again."
      )
    } finally {
      contextUpdate.current = null
      setUpdatingContext(false)
    }
  }

  // Show a confirmed or cancelled action at once, before the transcript refetches.
  function updateAction(action: AssistantAction) {
    client.setQueryData<{ pages: TurnPage[]; pageParams: unknown[] }>(
      turnsKey,
      (data) =>
        data && {
          ...data,
          pages: data.pages.map((page) => ({
            ...page,
            items: page.items.map((turn) => ({
              ...turn,
              actions: replaceAction(turn.actions, action),
            })),
          })),
        }
    )
    setOverlay((previous) =>
      previous.map((message) => ({
        ...message,
        actions: replaceAction(message.actions, action),
      }))
    )
  }

  return {
    ownerId,
    messages,
    busy,
    saved,
    updatingContext,
    contextMarks,
    compactContext: () => void updateContext("compact"),
    clearContext: () => void updateContext("clear"),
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
    retry: () => failed && send(failed.content, failed.options),
    send,
    stop: () => {
      active.current?.abort()
      contextUpdate.current?.abort()
    },
    reset: () => switchConversation(crypto.randomUUID(), false),
    conversationId,
    updateAction,
    selectConversation: (id: string) => switchConversation(id, true),
  }
}
