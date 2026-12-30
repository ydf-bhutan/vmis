"use client"
import { useEffect, useRef } from "react"
import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { applicationKeys } from "@/features/coordinators/hooks/use-coordinators"
import { getAccessToken } from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"
import { ApiError, getApiBaseUrl, readRetryAfter } from "@/lib/api/http"
import { getPreferences, inbox, unreadCount } from "../api/notifications-api"

export const notificationKeys = {
  all: (id?: string) => ["notifications", id] as const,
}
// The server sends something at least every ten seconds.
const STREAM_SILENCE_MS = 35000

function retry(count: number, error: Error) {
  return (
    !(
      error instanceof ApiError &&
      [401, 403, 404, 422, 429].includes(error.status)
    ) && count < 2
  )
}
export function useUnreadCount() {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...notificationKeys.all(owner), "count"],
    queryFn: ({ signal }) => unreadCount(signal),
    enabled: Boolean(owner),
    refetchInterval: 60000,
    retry,
  })
}
export function useInbox(unreadOnly = false, enabled = true, limit = 20) {
  const owner = useCurrentUser().data?.id
  return useInfiniteQuery({
    queryKey: [...notificationKeys.all(owner), "inbox", unreadOnly, limit],
    queryFn: ({ pageParam, signal }) =>
      inbox(pageParam, unreadOnly, limit, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.meta.next_cursor ?? undefined,
    enabled: Boolean(owner && enabled),
    retry,
  })
}
export function useNotificationPreferences(enabled = true) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...notificationKeys.all(owner), "preferences"],
    queryFn: ({ signal }) => getPreferences(signal),
    enabled: Boolean(owner && enabled),
    staleTime: 300000,
    retry,
  })
}
type Hint = { account: boolean; spread: number }

function readHint(event: string): Hint {
  try {
    const data = JSON.parse(/^data: (.*)$/m.exec(event)?.[1] ?? "")
    return {
      account: data.account !== false,
      spread: Math.min(Math.max(Number(data.spread) || 0, 0), 20000),
    }
  } catch {
    return { account: true, spread: 0 }
  }
}

export function useNotificationRefresh(includePreferences = false) {
  const client = useQueryClient(),
    owner = useCurrentUser().data?.id
  return () =>
    client.invalidateQueries({
      queryKey: notificationKeys.all(owner),
      predicate: (query) =>
        includePreferences || query.queryKey[2] !== "preferences",
    })
}

/** Refresh loaded lists when polling, rather than the stream, finds a new count. */
export function useInboxFollowsCount() {
  const owner = useCurrentUser().data?.id,
    client = useQueryClient(),
    { data: count, dataUpdatedAt } = useUnreadCount(),
    previous = useRef<{ owner?: string; count?: number }>({})
  useEffect(() => {
    const before = previous.current
    previous.current = { owner, count }
    if (
      before.owner !== owner ||
      before.count === undefined ||
      count === undefined ||
      before.count === count
    )
      return
    void client.invalidateQueries({
      queryKey: [...notificationKeys.all(owner), "inbox"],
      // A list fetched together with this count is already current.
      predicate: (query) =>
        query.state.fetchStatus === "idle" &&
        query.state.dataUpdatedAt < dataUpdatedAt - 1000,
    })
  }, [owner, client, count, dataUpdatedAt])
}

export function useNotificationStream() {
  const owner = useCurrentUser().data?.id,
    client = useQueryClient()
  useEffect(() => {
    if (!owner) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    let accountTimer: ReturnType<typeof setTimeout> | undefined
    let pending = false
    let account = false
    function refreshAccount() {
      clearTimeout(accountTimer)
      accountTimer = undefined
      void client.invalidateQueries({ queryKey: userQueryKeys.current() })
    }
    function changed(hint: Hint) {
      account ||= hint.account
      if (!pending) {
        pending = true
        timer = setTimeout(
          () => {
            pending = false
            void client.invalidateQueries({
              queryKey: notificationKeys.all(owner),
              predicate: (query) => query.queryKey[2] !== "preferences",
            })
            // The profile and permissions are costly to load, so only when they
            // may have changed. The lists below refresh only while on screen.
            if (account) refreshAccount()
            account = false
            void client.invalidateQueries({
              queryKey: [...userQueryKeys.all, "portfolio", owner, "me"],
            })
            void client.invalidateQueries({ queryKey: ["onboarding", owner] })
            void client.invalidateQueries({
              queryKey: ["volunteer-applications", owner],
            })
            void client.invalidateQueries({
              queryKey: ["my-coordinator-applications", owner],
            })
            void client.invalidateQueries({
              queryKey: ["my-coordinator-application", owner],
            })
            void client.invalidateQueries({ queryKey: applicationKeys.all })
          },
          250 + Math.random() * hint.spread
        )
      }
    }
    async function connect() {
      let failures = 0
      let connectedBefore = false
      while (!controller.signal.aborted) {
        let retryAfter = 0
        let connectedAt = 0
        let expired = false
        let silence: ReturnType<typeof setTimeout> | undefined
        // A connection can die without an error, such as after sleep.
        const connection = new AbortController()
        const heard = () => {
          clearTimeout(silence)
          silence = setTimeout(() => connection.abort(), STREAM_SILENCE_MS)
        }
        const stop = () => connection.abort()
        controller.signal.addEventListener("abort", stop, { once: true })
        try {
          const token = getAccessToken() ?? (await refreshAccessToken())
          heard()
          const response = await fetch(
            `${getApiBaseUrl()}/api/v1/me/notifications/stream`,
            {
              headers: {
                Authorization: `Bearer ${token}`,
                Accept: "text/event-stream",
              },
              signal: connection.signal,
              credentials: "omit",
              cache: "no-store",
            }
          )
          if (response.status === 401) {
            await refreshAccessToken()
            throw new Error("Session refreshed")
          }
          if ([403, 404].includes(response.status)) return
          if (response.status === 429) {
            retryAfter = readRetryAfter(response.headers) ?? 0
          }
          if (!response.ok || !response.body)
            throw new Error("Stream unavailable")
          connectedAt = Date.now()
          // A role change may have been missed while disconnected. After an API
          // restart every tab does this, so it is spread over a minute.
          if (connectedBefore)
            accountTimer ??= setTimeout(refreshAccount, Math.random() * 60000)
          connectedBefore = true
          const reader = response.body.getReader(),
            decoder = new TextDecoder()
          let buffer = ""
          try {
            while (!controller.signal.aborted) {
              const { value, done } = await reader.read()
              if (done) break
              heard()
              buffer = (
                buffer + decoder.decode(value, { stream: true })
              ).replace(/\r\n/g, "\n")
              if (buffer.length > 65536)
                throw new Error("Invalid notification stream")
              let end
              while ((end = buffer.indexOf("\n\n")) !== -1) {
                const event = buffer.slice(0, end)
                buffer = buffer.slice(end + 2)
                // Also sent once the server is listening, which closes the
                // gap between loading the inbox and receiving live updates.
                if (/^event: notifications\.changed$/m.test(event))
                  changed(readHint(event))
                if (/^event: session-expired$/m.test(event)) {
                  expired = true
                  break
                }
              }
              if (expired) break
            }
          } finally {
            await reader.cancel().catch(() => undefined)
          }
          if (expired) await refreshAccessToken()
        } catch (error) {
          if (controller.signal.aborted) return
          if (error instanceof ApiError) {
            if (error.status === 401) return
            retryAfter = Math.max(retryAfter, error.retryAfterSeconds ?? 0)
          }
        } finally {
          clearTimeout(silence)
          controller.signal.removeEventListener("abort", stop)
        }
        if (connectedAt && Date.now() - connectedAt >= 10000) failures = 0
        const backoff = Math.min(30000, 1000 * 2 ** Math.min(++failures, 5))
        // An API restart disconnects every tab together, so spread them out.
        // A renewed session only concerns this one.
        const spread = expired ? 1000 : connectedAt ? 10000 : backoff
        const delay =
          Math.max(backoff, retryAfter * 1000) + Math.random() * spread
        await new Promise<void>((resolve) => {
          function finish() {
            clearTimeout(timeout)
            controller.signal.removeEventListener("abort", finish)
            resolve()
          }
          const timeout = setTimeout(finish, delay)
          controller.signal.addEventListener("abort", finish, { once: true })
          if (controller.signal.aborted) finish()
        })
      }
    }
    void connect()
    return () => {
      controller.abort()
      clearTimeout(timer)
      clearTimeout(accountTimer)
    }
  }, [owner, client])
}
