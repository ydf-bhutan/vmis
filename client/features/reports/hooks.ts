"use client"

import { useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { getReportRows, getReportsOverview } from "./api"
import type { ReportFilters, ReportKind } from "./types"

export function useReportsOverview(filters: ReportFilters) {
  const account = useCurrentUser().data?.id ?? "signed-out"
  return useQuery({
    queryKey: ["reports", account, "overview", filters],
    queryFn: ({ signal }) => getReportsOverview(filters, signal),
    enabled: account !== "signed-out",
  })
}

export function useReportRows(
  kind: ReportKind,
  page: number,
  pageSize: number,
  search: string,
  sortOrder: "asc" | "desc",
  filters: ReportFilters,
  active = true
) {
  const account = useCurrentUser().data?.id ?? "signed-out"
  return useQuery({
    queryKey: [
      "reports",
      account,
      kind,
      page,
      pageSize,
      search,
      sortOrder,
      filters,
    ],
    queryFn: ({ signal }) =>
      getReportRows(kind, page, pageSize, search, sortOrder, filters, signal),
    enabled: account !== "signed-out" && active,
  })
}
