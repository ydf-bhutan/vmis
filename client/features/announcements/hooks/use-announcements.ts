"use client"

import { useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  getAnnouncement,
  getAnnouncementOptions,
  listAnnouncements,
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
