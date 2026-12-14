"use client"
import { useEffect } from "react"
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

export function useNotificationStream() {
  const owner = useCurrentUser().data?.id,
    client = useQueryClient()
  useEffect(() => {
    if (!owner) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    let pending = false
    function changed() {
      if (!pending) {
        pending = true
        timer = setTimeout(() => {
          pending = false
          void client.invalidateQueries({
            queryKey: notificationKeys.all(owner),
            predicate: (query) => query.queryKey[2] !== "preferences",
          })
          // A review notification can update the application and effective permissions.
          void client.invalidateQueries({ queryKey: userQueryKeys.current() })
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
        }, 250)
      }
    }
    async function connect() {
      let failures = 0
      while (!controller.signal.aborted) {
        let retryAfter = 0
        try {
          const token = getAccessToken() ?? (await refreshAccessToken())
          const response = await fetch(
            `${getApiBaseUrl()}/api/v1/me/notifications/stream`,
            {
              headers: {
                Authorization: `Bearer ${token}`,
                Accept: "text/event-stream",
              },
              signal: controller.signal,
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
          const connectedAt = Date.now()
          changed() // REST reconciliation closes any subscribe/reconnect gap.
          const reader = response.body.getReader(),
            decoder = new TextDecoder()
          let buffer = "",
            expired = false
          try {
            while (!controller.signal.aborted) {
              const { value, done } = await reader.read()
              if (done) break
              buffer = (
                buffer + decoder.decode(value, { stream: true })
              ).replace(/\r\n/g, "\n")
              if (buffer.length > 65536)
                throw new Error("Invalid notification stream")
              let end
              while ((end = buffer.indexOf("\n\n")) !== -1) {
                const event = buffer.slice(0, end)
                buffer = buffer.slice(end + 2)
                if (/^event: (notifications\.changed|connected)$/m.test(event))
                  changed()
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
          if (Date.now() - connectedAt >= 10000) failures = 0
          if (expired) await refreshAccessToken()
        } catch (error) {
          if (controller.signal.aborted) return
          if (error instanceof ApiError) {
            if (error.status === 401) return
            retryAfter = Math.max(retryAfter, error.retryAfterSeconds ?? 0)
          }
        }
        const backoff = Math.min(30000, 1000 * 2 ** Math.min(++failures, 5))
        const delay =
          Math.max(backoff, retryAfter * 1000) + Math.random() * 1000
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
      if (timer) clearTimeout(timer)
    }
  }, [owner, client])
}
