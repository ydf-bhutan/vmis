"use client"

import { useQuery } from "@tanstack/react-query"
import { z } from "zod"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { checkUsernameAvailability } from "../api/account-api"

export const usernameSchema = z
  .string()
  .trim()
  .min(3, "Use at least 3 characters.")
  .max(100, "Use 100 characters or fewer.")
  .regex(
    /^[A-Za-z0-9_.-]+$/,
    "Use letters, numbers, dots, underscores or hyphens."
  )
  .transform((value) => value.toLowerCase())

export function usernameAvailabilityKey(accountId: string, username: string) {
  return ["users", "username-availability", accountId, username] as const
}

export function useUsernameAvailability(
  accountId: string,
  value: string,
  currentUsername: string,
  enabled: boolean
) {
  const parsed = usernameSchema.safeParse(value)
  const username = parsed.success ? parsed.data : ""
  const debounced = useDebouncedValue(username, 400)
  const unchanged = username === currentUsername.toLowerCase()
  const query = useQuery({
    queryKey: usernameAvailabilityKey(accountId, debounced),
    queryFn: ({ signal }) => checkUsernameAvailability(debounced, signal),
    enabled:
      enabled && Boolean(debounced) && username === debounced && !unchanged,
    staleTime: 10_000,
    gcTime: 60_000,
    retry: false,
    refetchOnWindowFocus: false,
  })
  const checking =
    enabled &&
    parsed.success &&
    !unchanged &&
    (username !== debounced || query.isFetching || query.isPending)
  // Never expose a previous input's result while the next check is pending.
  const result = username === debounced && !unchanged ? query.data : undefined
  return {
    username,
    unchanged,
    error: parsed.success ? null : parsed.error.issues[0].message,
    checking,
    result,
    failed: username === debounced && query.isError,
    retry: query.refetch,
  }
}
