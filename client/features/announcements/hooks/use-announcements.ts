"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  getAnnouncement,
  getAnnouncementFeed,
  getAnnouncementOptions,
  listAnnouncementReaders,
  listAnnouncements,
  markAllAnnouncementsRead,
  markAnnouncementRead,
} from "../api/announcements-api"
import type { AnnouncementFilters } from "../types/announcement"

export const announcementKeys = { all: ["announcements"] as const }
function retry(count: number, error: Error) {
  return (
    !(
      error instanceof ApiError &&
      [401, 403, 404, 409, 422].includes(error.status)
    ) && count < 2
  )
}
export function useAnnouncements(filters: AnnouncementFilters) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...announcementKeys.all, owner, "list", filters],
    queryFn: ({ signal }) => listAnnouncements(filters, signal),
    enabled: Boolean(owner),
    retry,
  })
}
export function useAnnouncement(id?: string) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...announcementKeys.all, owner, "detail", id],
    queryFn: ({ signal }) => getAnnouncement(id!, signal),
    enabled: Boolean(owner && id),
    retry,
  })
}
export function useAnnouncementOptions(enabled = true) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...announcementKeys.all, owner, "options"],
    queryFn: ({ signal }) => getAnnouncementOptions(signal),
    enabled: Boolean(owner && enabled),
    retry,
  })
}
/** Unread count and latest news for the banner and dashboard. */
export function useAnnouncementFeed(enabled = true) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...announcementKeys.all, owner, "feed"],
    queryFn: ({ signal }) => getAnnouncementFeed(signal),
    enabled: Boolean(owner && enabled),
    staleTime: 60_000,
    refetchInterval: 5 * 60_000,
    retry,
  })
}
export function useAnnouncementReaders(
  id: string,
  page: number,
  enabled = true
) {
  const owner = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...announcementKeys.all, owner, "readers", id, page],
    queryFn: ({ signal }) => listAnnouncementReaders(id, page, signal),
    enabled: Boolean(owner && enabled),
    placeholderData: (previous) => previous,
    retry,
  })
}
/** Record that the reader opened an announcement, then refresh unread state. */
export function useMarkAnnouncementRead() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => markAnnouncementRead(id),
    onSuccess: () =>
      client.invalidateQueries({ queryKey: announcementKeys.all }),
  })
}
export function useMarkAllAnnouncementsRead() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: markAllAnnouncementsRead,
    onSuccess: () =>
      client.invalidateQueries({ queryKey: announcementKeys.all }),
  })
}
