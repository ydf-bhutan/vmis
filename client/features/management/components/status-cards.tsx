"use client"
import { useQuery, type QueryKey } from "@tanstack/react-query"
import {
  Archive,
  CalendarClock,
  CircleCheck,
  CirclePause,
  CircleX,
  Clock3,
  EyeOff,
  FileCheck,
  TriangleAlert,
  Undo2,
  type LucideIcon,
} from "lucide-react"
import { StatCards } from "@/components/stat-cards"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { isTransientApiError } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"

const icons: Record<string, LucideIcon> = {
  PENDING: Clock3,
  REVISION_REQUIRED: Undo2,
  FAILED: TriangleAlert,
  ACTIVE: CircleCheck,
  APPROVED: CircleCheck,
  VERIFIED: CircleCheck,
  ISSUED: CircleCheck,
  PUBLISHED: CircleCheck,
  UNPUBLISHED: EyeOff,
  REJECTED: CircleX,
  SUSPENDED: CirclePause,
  INACTIVE: CirclePause,
  ARCHIVED: Archive,
  NEEDS_ATTENTION: TriangleAlert,
  READY_TO_REVIEW: FileCheck,
  REVIEW_DUE: CalendarClock,
}

/**
 * How many records of a list have each status. `family` is the query key that a
 * decision already invalidates, so the numbers refresh together with the list.
 */
export function useStatusCounts(
  family: QueryKey,
  path: string,
  options: { enabled?: boolean; refetchInterval?: number } = {}
) {
  const user = useCurrentUser().data?.id
  return useQuery({
    queryKey: [...family, "status-counts", path, user ?? "anonymous"],
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<ApiResponse<Record<string, number>>>(
          path,
          { signal }
        )
      ).data,
    enabled: Boolean(user) && options.enabled !== false,
    refetchInterval: options.refetchInterval,
    retry: (count, error) => count < 2 && isTransientApiError(error),
  })
}

/** Cards for the chosen statuses. Labels come from the list's filter menu. */
export function StatusCards({
  label,
  counts,
  statuses,
  options,
  value,
  cleared,
  onChange,
  className,
}: {
  label: string
  counts: { data?: Record<string, number>; isPending: boolean }
  statuses: readonly string[]
  options: readonly { value: string; label: string }[]
  value: string
  /** The filter after pressing the selected card again. */
  cleared: string
  onChange: (status: string) => void
  className?: string
}) {
  return (
    <StatCards
      label={label}
      className={className}
      pending={counts.isPending}
      cards={statuses.map((status) => ({
        label: options.find((option) => option.value === status)?.label ?? "",
        value: counts.data?.[status],
        icon: icons[status],
        pressed: value === status,
        onPress: () => onChange(value === status ? cleared : status),
      }))}
    />
  )
}
